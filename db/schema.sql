-- Enable UUID and Vector extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS vector;

-- Table to store high-level clinical workflow templates
CREATE TABLE IF NOT EXISTS workflow_templates (
    template_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    description TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Table to store expert configurations and their JSONB task definitions
CREATE TABLE IF NOT EXISTS expert_twin_configs (
    config_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    doctor_id UUID NOT NULL,
    workflow_config JSONB NOT NULL,
    active_version VARCHAR(50) NOT NULL DEFAULT '1.0.0',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Table to store clinical protocols and onboarding summaries
CREATE TABLE IF NOT EXISTS knowledge_chunks (
    chunk_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    config_id UUID REFERENCES expert_twin_configs(config_id) ON DELETE CASCADE,
    order_index INT NOT NULL, -- Non-Negotiable: Enforce sequential ordering to prevent title overwrites
    content TEXT NOT NULL,
    embedding VECTOR(1536), -- Vector embeddings (OpenAI 1536 size)
    metadata JSONB DEFAULT '{}'::jsonb,
    CONSTRAINT uq_config_order UNIQUE (config_id, order_index)
);

-- Active session checkpointer to support state pauses and manual interventions
CREATE TABLE IF NOT EXISTS active_sessions (
    session_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL,
    config_id UUID REFERENCES expert_twin_configs(config_id),
    current_node VARCHAR(100) NOT NULL DEFAULT 'start',
    graph_state JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_paused BOOLEAN NOT NULL DEFAULT FALSE,
    requires_review BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Audit trail for all autonomous execution steps
CREATE TABLE IF NOT EXISTS glass_box_audit_logs (
    log_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID REFERENCES active_sessions(session_id) ON DELETE CASCADE,
    step_name VARCHAR(100) NOT NULL,
    prompt_used TEXT NOT NULL,
    response_generated TEXT NOT NULL,
    retrieved_chunk_ids UUID[] DEFAULT '{}',
    classification_score NUMERIC(5,4),
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Indexing for semantic searching and query efficiency
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_embedding 
ON knowledge_chunks 
USING hnsw (embedding vector_cosine_ops);

-- Similarity matching function for HRAG Layer 1 routing
CREATE OR REPLACE FUNCTION match_knowledge_chunks(
    query_embedding VECTOR(1536),
    match_threshold FLOAT,
    match_count INT
)
RETURNS TABLE (
    chunk_id UUID,
    config_id UUID,
    order_index INT,
    content TEXT,
    metadata JSONB,
    similarity FLOAT
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    SELECT
        kc.chunk_id,
        kc.config_id,
        kc.order_index,
        kc.content,
        kc.metadata,
        1 - (kc.embedding <=> query_embedding) AS similarity
    FROM knowledge_chunks kc
    WHERE 1 - (kc.embedding <=> query_embedding) > match_threshold
    ORDER BY kc.embedding <=> query_embedding
    LIMIT match_count;
END;
$$;
