from museum_api.infrastructure.database import connection as db

# kiem tra quyen cua tai khoan

def is_admin(user_id: int) -> bool:
    user = db.fetch_one(
        "select is_admin from users where id = %s",
        (user_id,),
    )
    return bool(user and user["is_admin"])

#lay danh sach hien vat dang co

def list_published():
    return db.fetch_all(
                """
        select slug, name, artifact_type, era,
               discovery_location, image_url, description
        from artifacts
        where status = 'published'
        order by created_at desc, id desc
        """
    )

#tao hien vat o trang thai nhap

def find_published_by_slug(slug: str):
    return db.fetch_one(
        """
        select slug, name, artifact_type, era, discovery_location,
               image_url, description, detail_metadata
        from artifacts
        where slug = %s and status = 'published'
        """,
        (slug,),
    )


def image_exists(filename: str) -> bool:
    return db.fetch_one(
        "select 1 from public.artifact_images where filename = %s",
        (filename,),
    ) is not None


#THEM ANH  VAO DATABASE
def insert_image(filename: str, content_type: str, content: bytes):
    db.execute(
        """
        insert into public.artifact_images (filename, content_type, content)
        values (%s, %s, %s)
        on conflict (filename) do nothing
        """,
        (filename, content_type, content),
    )


def find_published_image(filename: str, image_url: str):
    return db.fetch_one(
        """
        select image.content_type, image.content
        from public.artifact_images as image
        where image.filename = %s
          and exists (
              select 1 from artifacts where image_url = %s and status = 'published'
          )
        """,
        (filename, image_url),
    )


def insert_draft(slug: str, data: dict):
    return db.fetch_one(
          """
        insert into artifacts (
            slug, name, artifact_type, era,
            discovery_location, image_url, description, status
        )
        values (
            %(slug)s, %(name)s, %(artifact_type)s, %(era)s,
            %(discovery_location)s, %(image_url)s, %(description)s, 'draft'
        )
        on conflict (slug) do nothing
        returning id, slug, name, artifact_type, era,
                  discovery_location, image_url, description, status
        """,
        {**data, "slug": slug},
    )

#ham lay hien vat o tat ca trang thai

def list_for_admin():
    return db.fetch_all(
        """
        select id, slug, name, artifact_type, era,
               discovery_location, image_url, description, status
        from artifacts
        order by created_at desc, id desc
        """
    )

#sua

def update_artifact(artifact_id: int, data: dict):
    return db.fetch_one(
        """
        update artifacts
        set name = %(name)s,
            artifact_type = %(artifact_type)s,
            era = %(era)s,
            discovery_location = %(discovery_location)s,
            image_url = %(image_url)s,
            description = %(description)s,
            updated_at = now()
        where id = %(artifact_id)s
        returning id, slug, name, artifact_type, era,
                  discovery_location, image_url, description, status
        """,
        {**data, "artifact_id": artifact_id},
    )

def update_status(artifact_id: int, status: str, allowed_from: list[str]):
    return db.fetch_one(
        """
        update artifacts
        set status = %s, updated_at = now()
        where id = %s and status = any(%s)
        returning id, slug, name, status
        """,
        (status, artifact_id, allowed_from),
    )


def artifact_exists(artifact_id: int) -> bool:
    row = db.fetch_one(
        "select id from artifacts where id = %s",
        (artifact_id,),
    )
    return row is not None

#xoa ban nhap
def delete_draft(artifact_id: int):
    return db.fetch_one(
                """
        delete from artifacts
        where id = %s and status = 'draft'
        returning id
        """,
        (artifact_id,),
    )


#===PHAN TRANG

def list_published_page(limit: int, offset: int, name: str = ""):
    return db.fetch_one(
        """
        with matching as (
            select slug, name, artifact_type, image_url, created_at, id
            from artifacts
            where status = 'published'
              and strpos(lower(name), lower(%s)) > 0
        ),
        page_items as (
            select *
            from matching
            order by created_at desc, id desc
            limit %s offset %s
        )
        select (select count(*) from matching) as total,
               coalesce(
                   jsonb_agg(
                       jsonb_build_object(
                           'slug', slug, 'name', name,
                           'artifact_type', artifact_type, 'image_url', image_url
                       )
                       order by created_at desc, id desc
                   ),
                   '[]'::jsonb
               ) as items
        from page_items
        """,
        (name, limit, offset),
    )
