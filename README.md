# Helpdesk Agent tối thiểu — TechGear VN (Lab Buổi 1)

## 1. Doanh nghiệp hư cấu

**TechGear VN** là cửa hàng bán lẻ trực tuyến chuyên cung cấp thiết bị và phụ kiện công nghệ tại Việt Nam (bàn phím cơ, chuột không dây, tai nghe, sạc nhanh, màn hình). Doanh nghiệp hỗ trợ giao hàng toàn quốc và chăm sóc khách hàng qua kênh chat trực tuyến/hotline.

## 2. Năm loại yêu cầu khách hàng thường gửi

1. **Tra cứu trạng thái đơn hàng (`check_order`)**
   - **Mô tả:** Khách hàng hỏi đơn hàng đang ở trạng thái nào, đã bàn giao vận chuyển chưa hoặc dự kiến khi nào nhận được hàng (thường kèm mã đơn hàng `order_id` hoặc số điện thoại `phone`).
   - **Ví dụ:**
     - *"Đơn hàng TG1024 của mình giao tới đâu rồi shop?"*
     - *"Kiểm tra giúp mình đơn theo số 0901234567 xem đã xuất kho chưa."*

2. **Kiểm tra tồn kho & sản phẩm (`check_inventory`)**
   - **Mô tả:** Khách hàng hỏi sản phẩm hoặc phiên bản cụ thể hiện còn hàng không, số lượng tồn kho còn bao nhiêu và giá bán hiện tại.
   - **Ví dụ:**
     - *"Bàn phím cơ Keychron K2 bản switch Brown còn hàng không ạ?"*
     - *"Chuột không dây Logitech MX Master 3S màu đen hiện còn bao nhiêu chiếc?"*

3. **Chính sách đổi trả & bảo hành (`return_warranty`)**
   - **Mô tả:** Khách hàng hỏi về điều kiện đổi trả, thời hạn bảo hành hoặc quy trình gửi bảo hành khi thiết bị gặp sự cố kỹ thuật.
   - **Ví dụ:**
     - *"Tai nghe mình mua tuần trước bị rè một bên thì có được đổi mới không?"*
     - *"Sạc nhanh TechGear được bảo hành bao lâu và gửi bảo hành ở đâu?"*

4. **Hủy hoặc thay đổi thông tin đơn hàng (`modify_cancel_order`)**
   - **Mô tả:** Khách hàng yêu cầu hủy đơn, đổi địa chỉ nhận hàng hoặc cập nhật số điện thoại người nhận trước khi đơn được giao.
   - **Ví dụ:**
     - *"Cho mình đổi địa chỉ giao đơn TG1028 sang quận 3 giúp với."*
     - *"Mình đặt nhầm màu, nhờ shop hủy đơn TG1030 để mình đặt lại."*

5. **Khiếu nại & hỗ trợ sự cố sau nhận hàng (`complaint_support`)**
   - **Mô tả:** Khách hàng phản ánh nhận thiếu/sai sản phẩm, hàng bị móp méo hư hỏng khi vận chuyển, hoặc yêu cầu kết nối trực tiếp với nhân viên hỗ trợ.
   - **Ví dụ:**
     - *"Mình vừa nhận đơn TG1019 nhưng bên trong thiếu dây cáp sạc."*
     - *"Hộp màn hình bị rách và trầy góc khi nhận, cho mình gặp nhân viên xử lý gấp."*

## 3. Phạm vi Lab Buổi 1

Xây dựng một **Helpdesk Agent tối thiểu** cho **TechGear VN** theo lộ trình:
- Phân loại ý định khách hàng và trích xuất thông tin (`intent`, `order_id`, `phone`) bằng schema Pydantic.
- Cung cấp 2 tool đọc dữ liệu giả lập JSON: tra cứu đơn hàng và tra cứu tồn kho.
- Vận hành agent loop có giới hạn ngân sách bước và bộ phát hiện lặp để tự động dừng an toàn.
