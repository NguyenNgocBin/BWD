create table if not exists public.artifact_images (
    filename text primary key,
    content_type text not null check (
        content_type in ('image/jpeg', 'image/png', 'image/webp', 'image/gif')
    ),
    content bytea not null check (octet_length(content) between 1 and 5242880)
);

alter table public.artifact_images enable row level security;
