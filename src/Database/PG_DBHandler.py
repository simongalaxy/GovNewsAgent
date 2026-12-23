import os
from datetime import datetime
from pprint import pformat
from typing import List, Optional

import pandas as pd
import psycopg2
import psycopg2.extras
from pgvector.psycopg2 import register_vector
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

from src.Data.DataClasses import NewsItem, ParsedQuery
from src.Util.logger import Logger
from src.Util.Settings import settings


class PG_DBHandler:
    def __init__(self, logger: Logger):
        self.logger = logger

        # Neon database settings
        self.conn_str = settings.neon_connection_str
        self.db_name = settings.pgdatabase

        # Search result export path settings
        self.searching_results_path = settings.searching_results_path

        # Create persistent connection with autocommit
        self.conn = psycopg2.connect(self.conn_str)
        self.conn.autocommit = True

        self.logger.info(f"DBHandler initialized and connected to {self.db_name}")

        # Ensure database, extensions, and table are created
        self._ensure_database_exists()
        self._create_table()

        # Register pgvector type adapter after ensuring extension exists
        register_vector(self.conn)

        # Create search results folder if it doesn't exist
        self._create_folder()

    def _create_folder(self):
        os.makedirs(self.searching_results_path, exist_ok=True)

    def _ensure_database_exists(self) -> None:
        """Check if a PostgreSQL database exists. If not, create it."""
        self.conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)

        with self.conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s;", (self.db_name,))
            exists = cur.fetchone()

            if exists:
                self.logger.info(f"Database '{self.db_name}' already exists — skipping creation.")
            else:
                self.logger.info(f"Database '{self.db_name}' does not exist — creating now...")
                cur.execute(f'CREATE DATABASE "{self.db_name}";')
                self.logger.info(f"Database '{self.db_name}' created successfully.")

    def _create_table(self) -> None:
        create_table_query = """
        CREATE EXTENSION IF NOT EXISTS vector;
        
        CREATE TABLE IF NOT EXISTS GovPressReleases (
            id TEXT UNIQUE NOT NULL,
            title TEXT NOT NULL,
            content TEXT,
            url TEXT NOT NULL,
            published_date DATE,
            doc_type TEXT,
            key_message TEXT,
            key_message_embeddings vector(768),
            content_tsv tsvector GENERATED ALWAYS AS (
                to_tsvector('english', coalesce(title, '') || ' ' || coalesce(content, ''))
            ) STORED,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        );

        -- 1. Index for fast full-text search on content_tsv
        CREATE INDEX IF NOT EXISTS idx_govpressreleases_content_tsv 
        ON GovPressReleases USING GIN (content_tsv);

        -- 2. Index for fast semantic similarity search on key_message_embeddings
        CREATE INDEX IF NOT EXISTS idx_govpressreleases_key_message_embeddings
        ON GovPressReleases USING hnsw (key_message_embeddings vector_cosine_ops);

        -- 3. Index for fast filtering by date and doc_type
        CREATE INDEX IF NOT EXISTS idx_govpressreleases_date_doctype 
        ON GovPressReleases (published_date, doc_type);
        """
        try:
            with self.conn.cursor() as cur:
                cur.execute(create_table_query)
            self.logger.info("Table GovPressReleases verified/created successfully.")
        except Exception as e:
            self.logger.error(f"Failed to create table: {e}")
            raise

    # ---------------------------------------------------------
    # Upsert a news article
    # ---------------------------------------------------------
    def upsert_news(self, item: NewsItem) -> Optional[str]:
        """Insert or update a news item. Returns the id on success."""
        insert_query = """
        INSERT INTO GovPressReleases (
            id, title, content, url, published_date, doc_type, key_message, key_message_embeddings
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (id) DO UPDATE SET
            title = EXCLUDED.title,
            content = EXCLUDED.content,
            url = EXCLUDED.url,
            published_date = EXCLUDED.published_date,
            doc_type = EXCLUDED.doc_type,
            key_message = EXCLUDED.key_message,
            key_message_embeddings = EXCLUDED.key_message_embeddings,
            updated_at = NOW()
        RETURNING id;
        """

        values = (
            item.id,
            item.title,
            item.content,
            item.url,
            item.published_date,
            item.doc_type,
            item.key_message,
            item.key_message_embeddings,
        )

        try:
            with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(insert_query, values)
                row = cur.fetchone()

                if row:
                    inserted_id = row["id"]
                    self.logger.info(f"Upserted news with id - {inserted_id}")
                    return inserted_id
                else:
                    self.logger.warning(f"No row returned for news with id - {item.id}")
                    return None

        except Exception as e:
            self.logger.error(f"Error upserting news with id - {item.id}: {e}")
            return None

    # ---------------------------------------------------------
    # Full-Text Search (uses pre-computed content_tsv + GIN index)
    # ---------------------------------------------------------
    def query_full_text_search(self, parsed_query: ParsedQuery) -> List[dict]:
        base = """
            SELECT
                id,
                published_date,
                title,
                content,
                url,
                doc_type,
                key_message,
                key_message_embeddings
            FROM GovPressReleases
        """

        where_clauses = []
        params = []

        # 1. Date range filter
        if parsed_query.start_date and parsed_query.end_date:
            where_clauses.append("published_date BETWEEN %s AND %s")
            params.extend([parsed_query.start_date, parsed_query.end_date])
        elif parsed_query.start_date:
            where_clauses.append("published_date >= %s")
            params.append(parsed_query.start_date)
        elif parsed_query.end_date:
            where_clauses.append("published_date <= %s")
            params.append(parsed_query.end_date)

        # 2. Departments filter (OR logic across exact phrases)
        if parsed_query.departments:
            dept_queries = [f'"{dept.strip()}"' for dept in parsed_query.departments if dept.strip()]
            if dept_queries:
                dept_search_str = " OR ".join(dept_queries)
                where_clauses.append("content_tsv @@ websearch_to_tsquery('english', %s)")
                params.append(dept_search_str)

        # 3. Keywords filter (OR logic across phrases/terms)
        if parsed_query.keywords:
            kw_queries = [f'"{kw.strip()}"' for kw in parsed_query.keywords if kw.strip()]
            if kw_queries:
                kw_search_str = " OR ".join(kw_queries)
                where_clauses.append("content_tsv @@ websearch_to_tsquery('english', %s)")
                params.append(kw_search_str)

        # Assemble WHERE clause
        where_sql = f" WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
        sql = base + where_sql + " ORDER BY published_date ASC;"

        self.logger.info(f"Executing SQL: {sql} with params: {params}")

        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
            search_results = [dict(row) for row in rows]
            self.logger.info(f"Total search results retrieved: {len(search_results)}")
            if search_results:
                self.logger.info("First Search result: \n%s", pformat(search_results[0], indent=2))

            return search_results

    # ---------------------------------------------------------
    # Semantic Search (uses HNSW index on key_message_embeddings)
    # ---------------------------------------------------------
    def query_semantic_search(
        self,
        query_embedding: List[float],
        limit: int = 20,
        similarity_threshold: float = 0.5,
        parsed_query: Optional[ParsedQuery] = None,
    ) -> List[dict]:
        """Retrieve press releases ranked by cosine similarity to query_embedding."""
        where_clauses = ["key_message_embeddings IS NOT NULL"]
        params: list = [query_embedding, query_embedding, similarity_threshold]

        if parsed_query:
            if parsed_query.start_date and parsed_query.end_date:
                where_clauses.append("published_date BETWEEN %s AND %s")
                params.extend([parsed_query.start_date, parsed_query.end_date])
            elif parsed_query.start_date:
                where_clauses.append("published_date >= %s")
                params.append(parsed_query.start_date)
            elif parsed_query.end_date:
                where_clauses.append("published_date <= %s")
                params.append(parsed_query.end_date)

        params.extend([query_embedding, limit])
        where_sql = " AND ".join(where_clauses)

        sql = f"""
            SELECT
                id,
                published_date,
                title,
                content,
                url,
                doc_type,
                key_message,
                key_message_embeddings,
                1 - (key_message_embeddings <=> %s::vector) AS similarity
            FROM GovPressReleases
            WHERE {where_sql}
            AND 1 - (key_message_embeddings <=> %s::vector) >= %s
            ORDER BY key_message_embeddings <=> %s::vector ASC
            LIMIT %s;
            """
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
            return [dict(row) for row in rows]


    # ---------------------------------------------------------
    # Export Results
    # ---------------------------------------------------------
    def export_to_excel(self, search_results: List[dict], parsed_query: ParsedQuery) -> None:
        df = pd.DataFrame(search_results)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"search_results_{timestamp}.xlsx"
        df.to_excel(os.path.join(self.searching_results_path, filename), index=False)
        self.logger.info(f"Exported search results to {filename}")

        return