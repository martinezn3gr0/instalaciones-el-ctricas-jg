-- Schema bot WhatsApp (Evolution + Flutter panel)
-- Ejecutar en Supabase SQL Editor si hace falta

CREATE TABLE IF NOT EXISTS public.tips_electricos (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tip text NOT NULL,
  tema text,
  canal_id text,
  enviado boolean NOT NULL DEFAULT false,
  enviado_at timestamptz,
  estado text NOT NULL DEFAULT 'pendiente',
  error_msg text,
  meta_message_id text,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.clientes (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  telefono text NOT NULL,
  nombre text,
  tipo_trabajo text,
  ubicacion text,
  urgencia text,
  mensaje_original text,
  resumen text,
  message_id text,
  meta_wamid text,
  es_cliente_potencial boolean NOT NULL DEFAULT true,
  respondido boolean NOT NULL DEFAULT false,
  estado text NOT NULL DEFAULT 'nuevo',
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.whatsapp_eventos (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  message_id text NOT NULL,
  telefono text,
  tipo text NOT NULL DEFAULT 'mensaje',
  payload jsonb,
  processed_at timestamptz NOT NULL DEFAULT now(),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS whatsapp_eventos_message_id_uidx
  ON public.whatsapp_eventos (message_id);

CREATE UNIQUE INDEX IF NOT EXISTS clientes_message_id_uidx
  ON public.clientes (message_id) WHERE message_id IS NOT NULL;

ALTER TABLE public.tips_electricos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.clientes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.whatsapp_eventos ENABLE ROW LEVEL SECURITY;

-- Lectura para anon (panel Flutter). Escribe el bot con service_role.
DO $$ BEGIN
  CREATE POLICY "anon read tips" ON public.tips_electricos FOR SELECT TO anon USING (true);
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE POLICY "anon read clientes" ON public.clientes FOR SELECT TO anon USING (true);
EXCEPTION WHEN duplicate_object THEN NULL; END $$;
