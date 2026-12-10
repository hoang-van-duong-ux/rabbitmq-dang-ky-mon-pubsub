# Thông báo đăng ký môn bằng Python và RabbitMQ

Khi một sinh viên đăng ký môn, chương trình Đăng ký phát một sự kiện lên exchange `fanout`. Email, Học phí và Thời khóa biểu mỗi bên có một queue riêng. Ba chương trình chỉ in kết quả ra terminal. Học phí dùng đơn giá 500.000 đồng/tín chỉ. Lịch sử gửi, học phí và danh sách môn được lưu cục bộ bằng SQLite tích hợp sẵn trong Python.

## Chạy trên Windows bằng PowerShell

Mở Docker Desktop. Tại thư mục chứa README, chạy các lệnh sau cho lần cài đầu tiên.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
docker run -d --name dkmon-rabbit -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 rabbitmq:4-management
```

Nếu container `dkmon-rabbit` đã tồn tại, dùng `docker start dkmon-rabbit`. Chờ lệnh sau in ra `Ping succeeded` trước khi chạy bài. Bạn có thể xem queue trong [RabbitMQ Management](http://localhost:15672) bằng tài khoản cục bộ `guest`, mật khẩu `guest`.

```powershell
docker exec dkmon-rabbit rabbitmq-diagnostics -q ping
```

## Chạy từng câu và chụp ảnh

Trong một cửa sổ PowerShell đủ rộng, chạy **một câu mỗi lần** theo lệnh dưới đây. Mỗi demo mở publisher và subscriber thành các tiến trình riêng, dùng một exchange mới và đọc kết quả qua RabbitMQ. Khi dòng “Đã kiểm tra xong” xuất hiện, nhấn **Win + Shift + S**, khoanh phần lệnh và log theo gợi ý của câu đó. Có thể chạy lại từng câu độc lập. Ảnh dưới đây cho thấy ba queue đang chạy trên RabbitMQ. Mỗi câu bên dưới có ảnh terminal của lần chạy tương ứng.

![Ba queue Email, Học phí và Thời khóa biểu trong RabbitMQ](image.png)

### Câu 1. Đăng ký một môn, cả ba bên có nhận được không?

```powershell
.\.venv\Scripts\python demo.py 1
```

Có. Khi SV01 đăng ký CSDL với 3 tín chỉ, Email in xác nhận, Học phí in tổng 1.500.000 đồng và Thời khóa biểu in CSDL. Cả ba dòng mang cùng mã thông báo vì exchange đã chuyển một bản vào từng queue được bind trước lúc gửi.

**Chụp** dòng Đăng ký và ba dòng xử lý có cùng UUID.

![Cùng một mã thông báo ở ba subscriber](image-1.png)

### Câu 2. Ba chương trình cùng đọc một queue thì sao?

```powershell
.\.venv\Scripts\python demo.py 2
```

Sáu thông báo được chia cho ba consumer đang đọc queue `thu-chung`. Trong lần chạy này, mỗi UUID xuất hiện ở đúng một dòng xử lý sau dòng phát tương ứng. Exchange đưa một bản vào queue chung và RabbitMQ giao từng bản cho một consumer đang sẵn sàng. Nếu consumer dừng trước khi xác nhận xử lý, thông báo có thể được giao lại.

**Chụp** ba dòng sẵn sàng cùng tên queue, các cặp gửi–nhận và dòng `Consumers=3 | Ready=0`.

![Ba consumer chia nhau xử lý sáu thông báo](image-2.png)

### Câu 3. Tắt Học phí, đăng ký năm môn rồi bật lại có nhận đủ không?

```powershell
.\.venv\Scripts\python demo.py 3
```

Có. Trong lúc Học phí tắt, broker báo `Consumers=0 | Ready=5`. Khi bật lại, Học phí xử lý đủ năm UUID của năm môn, mỗi môn 1 tín chỉ, nên tổng là 2.500.000 đồng. Nếu bị mất, cần kiểm tra queue đã được khai báo và bind **trước lúc phát**, đồng thời giữ queue khi consumer ngắt kết nối. Để chịu được cả việc khởi động lại broker, bài dùng queue durable và message persistent. Subscriber gửi ack sau khi ghi xong kết quả.

**Chụp** dòng `Ready=5` cùng năm dòng nhận sau khi Học phí bật lại.

![Năm thông báo chờ trong queue và được nhận đủ](image-3.png)

### Câu 4. Thêm chương trình Thống kê sĩ số có phải sửa Đăng ký không?

```powershell
.\.venv\Scripts\python demo.py 4
```

Giữ nguyên chương trình Đăng ký và thêm subscriber `thong_ke.py` có queue `si-so` gắn vào cùng exchange. Trong lần chạy, SV01 đăng ký trước khi queue sĩ số được bind. Hai lượt sau của SV02 và SV03 đến cả Email lẫn Thống kê, nên Thống kê lần lượt in 1 và 2 sinh viên. Con số này chỉ tính những lượt mà queue sĩ số đã quan sát.

**Chụp** lượt đăng ký đầu, thời điểm `si-so` sẵn sàng và hai dòng sĩ số tăng dần.

![Thêm queue sĩ số trong lúc publisher vẫn dùng cùng mã nguồn](image-4.png)

### Câu 5. Gửi cùng thông báo hai lần có bị cộng học phí hai lần không?

```powershell
.\.venv\Scripts\python demo.py 5
```

Nếu cứ cộng tiền sau mỗi lần nhận, môn 3 tín chỉ sẽ bị tính thành 3.000.000 đồng. Trong chương trình này, Đăng ký gửi lại đúng UUID cũ và Học phí dùng UUID làm khóa chính trong bảng phí. Lần đầu ghi 1.500.000 đồng. Lần hai gặp khóa trùng, chương trình bỏ qua bản ghi và tổng vẫn là 1.500.000 đồng.

**Chụp** cả hai dòng phát có cùng UUID, dòng “Đã cộng” và dòng “Bỏ qua bản trùng” có cùng tổng tiền.

![Gửi lại cùng UUID chỉ phát sinh một khoản học phí](image-5.png)

## Tự chạy bốn chương trình

Mở bốn terminal PowerShell cùng thư mục. Trong ba terminal đầu, mỗi terminal chạy **một** lệnh dưới đây. Chờ cả ba in “Sẵn sàng”.

```powershell
.\.venv\Scripts\python email_sv.py
.\.venv\Scripts\python hoc_phi.py
.\.venv\Scripts\python thoi_khoa_bieu.py
```

Trong terminal thứ tư, tạo đăng ký. Để thử gửi lại, lấy UUID từ dòng kết quả của lệnh đầu và thay vào lệnh thứ hai.

```powershell
.\.venv\Scripts\python dang_ky.py moi SV01 CSDL 3
.\.venv\Scripts\python dang_ky.py gui-lai <UUID>
```

Dùng Ctrl+C để dừng từng subscriber. Khi chạy thủ công, queue mang tên `dang-ky.email`, `dang-ky.hoc-phi`, `dang-ky.tkb`; bạn có thể xem cột **Ready** và **Consumers** trong giao diện quản lý khi thử câu 3. Dữ liệu cục bộ nằm trong `.data/` và được Git bỏ qua.
