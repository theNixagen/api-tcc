CREATE TABLE IF NOT EXISTS public.portarias (
    id SERIAL PRIMARY KEY,
    nome VARCHAR(80) NOT NULL UNIQUE
);
ALTER TABLE public.cameras ADD COLUMN IF NOT EXISTS portaria_id INTEGER REFERENCES public.portarias(id);
ALTER TABLE public.cameras ADD COLUMN IF NOT EXISTS ultimo_contato TIMESTAMPTZ;
ALTER TABLE public.cameras ADD COLUMN IF NOT EXISTS erro_captura TEXT;
ALTER TABLE public.leituras ADD COLUMN IF NOT EXISTS portaria_id INTEGER REFERENCES public.portarias(id);
ALTER TABLE public.leituras ADD COLUMN IF NOT EXISTS captura_id VARCHAR(36);
ALTER TABLE public.leituras ADD COLUMN IF NOT EXISTS imagem_objeto VARCHAR(160);
ALTER TABLE public.metadados_leitura ADD COLUMN IF NOT EXISTS recorte_objeto VARCHAR(160);
ALTER TABLE public.eventos ADD COLUMN IF NOT EXISTS portaria_id INTEGER REFERENCES public.portarias(id);
ALTER TABLE public.eventos ADD COLUMN IF NOT EXISTS leitura_id INTEGER REFERENCES public.leituras(id);
ALTER TABLE public.usuarios ADD COLUMN IF NOT EXISTS permissoes JSON;
CREATE UNIQUE INDEX IF NOT EXISTS uq_leituras_camera_captura ON public.leituras(camera_id, captura_id);
CREATE INDEX IF NOT EXISTS ix_leituras_portaria_data ON public.leituras(portaria_id, capturado_em, id);
CREATE INDEX IF NOT EXISTS ix_eventos_portaria_data ON public.eventos(portaria_id, data_hora, id);

UPDATE public.eventos e SET leitura_id = m.leitura_id
FROM public.metadados_leitura m
WHERE e.id = m.evento_id AND e.leitura_id IS NULL;
UPDATE public.eventos e SET leitura_id = r.leitura_id
FROM public.revisoes_leitura r
WHERE e.id = r.evento_id AND e.leitura_id IS NULL;

CREATE TABLE IF NOT EXISTS public.auditoria (
    id SERIAL PRIMARY KEY,
    entidade VARCHAR(30) NOT NULL,
    registro_id INTEGER NOT NULL,
    acao VARCHAR(20) NOT NULL,
    usuario_id INTEGER REFERENCES public.usuarios(id) ON DELETE SET NULL,
    usuario TEXT NOT NULL,
    alteracoes JSON NOT NULL,
    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_auditoria_registro ON public.auditoria(entidade, registro_id, id);

CREATE INDEX IF NOT EXISTS ix_leituras_captura ON public.leituras(capturado_em, id);
CREATE INDEX IF NOT EXISTS ix_eventos_leitura ON public.eventos(leitura_id);
CREATE INDEX IF NOT EXISTS ix_metadados_recorte ON public.metadados_leitura(recorte_objeto);

CREATE TABLE IF NOT EXISTS public.perfis (
    id SERIAL PRIMARY KEY,
    nome VARCHAR(80) NOT NULL UNIQUE,
    permissoes JSON NOT NULL
);
ALTER TABLE public.usuarios ADD COLUMN IF NOT EXISTS perfil_id INTEGER REFERENCES public.perfis(id);
