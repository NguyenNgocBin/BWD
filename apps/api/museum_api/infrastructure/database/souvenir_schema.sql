create table if not exists souvenir_products (
    id bigint generated always as identity primary key,
    slug text not null unique check (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
    name text not null check (btrim(name) <> ''),
    description text not null default '',
    image_url text not null check (btrim(image_url) <> ''),
    price_vnd bigint not null check (price_vnd >= 0),
    stock_quantity integer not null default 0 check (stock_quantity >= 0),
    is_active boolean not null default true,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists orders (
    id bigint generated always as identity primary key,
    order_code text not null unique check (btrim(order_code) <> ''),
    user_id integer not null references users(id),
    request_id uuid not null,
    request_fingerprint text not null check (request_fingerprint ~ '^[a-f0-9]{64}$'),
    status text not null default 'pending'
        check (status in ('pending', 'confirmed', 'shipping', 'delivered', 'cancelled', 'returning', 'returned')),
    recipient_name text not null check (btrim(recipient_name) <> ''),
    recipient_phone text not null check (btrim(recipient_phone) <> ''),
    shipping_province text not null check (btrim(shipping_province) <> ''),
    shipping_ward text not null check (btrim(shipping_ward) <> ''),
    shipping_address_line text not null check (btrim(shipping_address_line) <> ''),
    shipping_note text,
    subtotal_vnd bigint not null check (subtotal_vnd >= 0),
    shipping_fee_vnd bigint not null check (shipping_fee_vnd >= 0),
    total_vnd bigint not null check (total_vnd::numeric = subtotal_vnd::numeric + shipping_fee_vnd),
    tracking_code text,
    status_reason text,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    unique (user_id, request_id)
);

create table if not exists order_items (
    order_id bigint not null references orders(id),
    product_id bigint not null references souvenir_products(id),
    product_name text not null check (btrim(product_name) <> ''),
    unit_price_vnd bigint not null check (unit_price_vnd >= 0),
    quantity integer not null check (quantity > 0),
    restocked_quantity integer not null default 0 check (restocked_quantity between 0 and quantity),
    primary key (order_id, product_id)
);

create index if not exists orders_user_created_idx on orders (user_id, created_at desc, id desc);
create index if not exists orders_status_created_idx on orders (status, created_at desc, id desc);

alter table souvenir_products enable row level security;
alter table orders enable row level security;
alter table order_items enable row level security;
