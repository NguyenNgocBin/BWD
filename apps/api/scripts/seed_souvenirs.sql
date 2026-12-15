insert into souvenir_products (slug, name, description, image_url, price_vnd, stock_quantity)
values
    ('moc-khoa-trong-dong', 'Móc khóa trống đồng', 'Móc khóa lấy cảm hứng từ mặt trống đồng Đông Sơn.', '/assets/images/TrongDong.png', 59000, 15),
    ('buu-thiep-ngoc-lu', 'Bưu thiếp Ngọc Lũ', 'Bưu thiếp giới thiệu hoa văn trống Ngọc Lũ.', '/assets/images/ngocLu.gif', 29000, 24),
    ('so-tay-hoa-van-dong-son', 'Sổ tay hoa văn Đông Sơn', 'Sổ tay với họa tiết lấy cảm hứng từ hiện vật Đông Sơn.', '/assets/images/dongsonz3.jpg', 79000, 12),
    ('tranh-luu-niem-co-loa', 'Tranh lưu niệm Cổ Loa', 'Tranh trang trí chủ đề trống đồng Cổ Loa.', '/assets/images/coloa.png', 149000, 8),
    ('nam-cham-hoang-ha', 'Nam châm Hoàng Hạ', 'Nam châm trang trí lấy cảm hứng từ trống Hoàng Hạ.', '/assets/images/hoangha.png', 49000, 0)
on conflict (slug) do nothing;
