-- =============================================================================
-- Synthetic seed data for Academic DB (no real personal data)
-- =============================================================================
USE academic_db;

INSERT INTO students (student_id, full_name, email) VALUES
    ('SV001', 'Nguyen Van An (Demo)', 'sv001@example.edu.vn'),
    ('SV002', 'Tran Thi Binh (Demo)', 'sv002@example.edu.vn'),
    ('SV003', 'Le Hoang Cuong (Demo)', 'sv003@example.edu.vn'),
    ('SV004', 'Pham Minh Dung (Demo)', 'sv004@example.edu.vn'),
    ('SV005', 'Hoang Ngoc Em (Demo)', 'sv005@example.edu.vn'),
    ('SV006', 'Vu Quoc Giang (Demo)', 'sv006@example.edu.vn'),
    ('SV007', 'Dang Thi Hoa (Demo)', 'sv007@example.edu.vn'),
    ('SV008', 'Bui Tien Hung (Demo)', 'sv008@example.edu.vn'),
    ('SV009', 'Doan Kim Khanh (Demo)', 'sv009@example.edu.vn'),
    ('SV010', 'Ngo Tuan Kiet (Demo)', 'sv010@example.edu.vn'),
    ('SV011', 'Duong Thao Linh (Demo)', 'sv011@example.edu.vn'),
    ('SV012', 'Ly Gia Minh (Demo)', 'sv012@example.edu.vn'),
    ('SV013', 'Truong Ha My (Demo)', 'sv013@example.edu.vn'),
    ('SV014', 'Phan Duc Nam (Demo)', 'sv014@example.edu.vn'),
    ('SV015', 'Vo Thanh Nga (Demo)', 'sv015@example.edu.vn'),
    ('SV016', 'Dinh Huu Phuc (Demo)', 'sv016@example.edu.vn'),
    ('SV017', 'Mai Anh Quan (Demo)', 'sv017@example.edu.vn'),
    ('SV018', 'Trinh Thu Thao (Demo)', 'sv018@example.edu.vn'),
    ('SV019', 'Luong Quang Vinh (Demo)', 'sv019@example.edu.vn'),
    ('SV020', 'Cao Hai Yen (Demo)', 'sv020@example.edu.vn')
ON DUPLICATE KEY UPDATE
    full_name = VALUES(full_name),
    email = VALUES(email);

INSERT INTO courses (course_id, course_name, credits, tuition_fee) VALUES
    ('IT101', 'Nhap mon Tich hop He thong', 3, 1800000.00),
    ('IT102', 'Kien truc Phan mem', 3, 1800000.00),
    ('IT103', 'Co so Du lieu Phan tan', 4, 2400000.00),
    ('IT104', 'Lap trinh Mang & Middleware', 3, 1950000.00),
    ('IT105', 'An toan va Kiem thu He thong', 2, 1300000.00)
ON DUPLICATE KEY UPDATE
    course_name = VALUES(course_name),
    credits = VALUES(credits),
    tuition_fee = VALUES(tuition_fee);
