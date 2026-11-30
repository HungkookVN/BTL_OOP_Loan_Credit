# Quy ước code chung – Hệ thống Quản lý Khoản vay & Tín dụng

---

## 1. Đặt tên

| Loại | Quy tắc | Ví dụ |
|---|---|---|
| File, thư mục | `snake_case` | `loan_application.py`, `json_repository.py` |
| Lớp | `PascalCase` | `LoanApplication`, `RepaymentSchedule` |
| Interface (ABC chỉ có hàm trừu tượng) | Tiền tố `I` + `PascalCase` | `IRepository`, `ICreditScorer` |
| Lớp trừu tượng (có cả code dùng chung) | `PascalCase`, không có tiền tố | `Customer`, `Collateral` |
| Hàm, phương thức, biến | `snake_case`, hàm bắt đầu bằng động từ | `calculate_penalty()`, `get_approved()` |
| Hàm trả về `bool` | `is_` / `has_` / `can_` | `is_overdue()`, `can(action)` |
| Hằng số | `UPPER_SNAKE_CASE` | `APPLICATION_APPROVED` |
| Thuộc tính private | `self.__ten` (2 dấu gạch dưới) | `self.__amount` |
| Thuộc tính / hàm protected (cho lớp con dùng) | `self._ten` (1 dấu gạch dưới) | `self._user`, `_principal_for()` |

**Ngôn ngữ:**
- Tên lớp, hàm, biến: **tiếng Anh**.
- Docstring, comment, thông báo lỗi, chữ in ra màn hình: **tiếng Việt có dấu**.

---

## 2. Quy tắc phân tầng (quan trọng nhất)

Chiều gọi chỉ đi **một hướng**: `presentation → services → domain`, và `services → repositories`.

| Tầng | Được làm | Cấm |
|---|---|---|
| `presentation/` | `input()`, `print()`, đổi chuỗi nhập thành số/ngày, gọi service, bắt `LoanSystemError` | Tính toán, kiểm tra quy tắc nghiệp vụ, đọc/ghi file |
| `services/` | Điều phối một Use Case: lấy dữ liệu từ repo, gọi domain, lưu lại, phát sự kiện | `print()`, `input()` |
| `domain/` | Thuộc tính, kiểm tra dữ liệu, quy tắc nghiệp vụ (BR) | `print()`, `input()`, đọc/ghi file, import từ `services` hoặc `presentation` |
| `repositories/` | Đọc/ghi file JSON | Quy tắc nghiệp vụ |

**Quy tắc giữa 2 phân hệ:**
- `origination` (Hưng) và `servicing` (Hùng) **không được import lẫn nhau**.
- Hai phân hệ chỉ giao tiếp qua `domain/common/` (interface `IApprovedApplicationProvider`, DTO `ApprovedApplication`, `EventBus`).
- Lớp thật được "cắm" vào **duy nhất ở `main.py`**.

---

## 3. Import

```python
# 1. Thư viện chuẩn
from abc import ABC, abstractmethod
from datetime import date
from decimal import Decimal

# 2. Code của dự án – luôn import tuyệt đối từ "app."
from app.domain.common.exceptions import InvalidPaymentError
from app.domain.common.interfaces import IApprovedApplicationProvider
```

- Không dùng `from ... import *`.
- Không import tương đối kiểu `from ..common import x`.

---

## 4. Đóng gói

- **Mọi thuộc tính đều private** (`self.__x`). Bên ngoài đọc qua `@property`.
- Thuộc tính nào cho phép sửa thì có **setter kèm kiểm tra dữ liệu**. Constructor cũng gán qua setter, để dữ liệu sai bị chặn ngay từ lúc tạo.
- **Không trả ra list gốc** của thuộc tính private. Trả `tuple(...)` hoặc bản sao, để bên ngoài không sửa lén được.
- Thay đổi trạng thái chỉ qua phương thức có tên nghiệp vụ, ví dụ `approve()`, `settle()`. Không có setter cho `state` hay `status`.

```python
@property
def installments(self) -> tuple["Installment", ...]:
    return tuple(self.__installments)      # không trả self.__installments
```

---

## 5. Kiểu dữ liệu thống nhất

| Dữ liệu | Kiểu | Quy tắc |
|---|---|---|
| Tiền | `Decimal` | Tạo từ chuỗi: `Decimal("500000000")`, **không** `Decimal(500000000.0)`. Không bao giờ dùng `float`. |
| Làm tròn tiền | `Decimal` | Làm tròn đến 1 đồng: `x.quantize(Decimal("1"), rounding=ROUND_HALF_UP)`. Chỉ làm tròn **ở bước cuối** của mỗi kỳ. |
| Tỷ lệ, lãi suất | `Decimal` | Dạng thập phân: `Decimal("0.12")` là 12%/năm. Lãi tháng = lãi năm / 12. |
| Ngày | `datetime.date` | Không lưu ngày dạng chuỗi trong đối tượng. Hàm nào phụ thuộc "hôm nay" thì **nhận tham số `as_of: date`**, không tự gọi `date.today()`. |
| Mã định danh | `str` | Tiền tố + 4 chữ số (xem bảng dưới) |
| Vai trò, trạng thái | `Enum` | `Role.TELLER`, `LoanStatus.ACTIVE`. Không dùng chuỗi rời rạc như `"teller"`. Mọi Enum đặt chung trong `app/domain/common/enums.py`. |

**Tiền tố mã:**

| Đối tượng | Tiền tố | Ví dụ | Ai dùng |
|---|---|---|---|
| Nhân viên | `NV` | `NV0001` | Chung |
| Khách hàng | `KH` | `KH0001` | Hưng |
| Tài sản thế chấp | `TS` | `TS0001` | Hưng |
| Hồ sơ vay | `HS` | `HS0001` | Hưng |
| Khoản vay | `KV` | `KV0001` | Hùng |
| Giao dịch thanh toán | `GD` | `GD0001` | Hùng |

**Type hint bắt buộc** cho tham số và giá trị trả về của mọi hàm public.

---

## 6. Ngoại lệ (Exception)

- Mọi lỗi nghiệp vụ **kế thừa `LoanSystemError`** trong `domain/common/exceptions.py`. Không tự tạo exception ở chỗ khác.
- `domain` và `services` chỉ **ném** lỗi (`raise`), không bắt rồi nuốt mất.
- Chỉ `presentation` **bắt** lỗi:

```python
try:
    ...
except LoanSystemError as e:      # lỗi nghiệp vụ
    print(f"Lỗi: {e}")
except ValueError:                # người dùng gõ sai định dạng số/ngày
    print("Dữ liệu nhập không hợp lệ.")
```

- **Cấm `except:` trống** và cấm `except Exception: pass`.
- Thông báo lỗi bằng tiếng Việt và nói rõ giá trị sai, ví dụ `"Số tiền vay 600.000.000 vượt hạn mức 560.000.000"`.
- Muốn thêm exception mới: được thêm vào `exceptions.py`, ghi rõ comment BR nào và của ai.

---

## 7. Cấu hình

- Mọi con số ngưỡng (LTV, DTI, tỷ lệ phạt, số ngày nợ xấu, tuổi) và đường dẫn đều nằm trong `config/config.json`.
- Đọc cấu hình **chỉ qua module `app/config.py`**. Không mở `config.json` ở chỗ khác.
- Không gán cứng đường dẫn. Dùng `pathlib.Path`, đường dẫn tương đối tính từ thư mục chương trình.
- Giá trị tiền và tỷ lệ trong JSON viết dạng **chuỗi** (`"0.70"`), đọc vào thì đổi sang `Decimal`.

---

## 8. Lưu dữ liệu (JSON)

Mọi lớp cần lưu xuống file đều có 2 hàm:

```python
def to_dict(self) -> dict: ...

@classmethod
def from_dict(cls, data: dict) -> "TenLop": ...
```

Quy ước bên trong file JSON:
- Khoá (key) dạng `snake_case`, trùng tên thuộc tính (bỏ dấu `__`).
- `Decimal` lưu thành chuỗi: `"amount": "500000000"`.
- `date` lưu thành chuỗi ISO: `"due_date": "2026-12-15"`.
- `Enum` lưu theo `.value`: `"status": "active"`.
- Lớp có nhiều lớp con (`Customer`, `Collateral`, `LoanProduct`) lưu thêm khoá `"type"` để `from_dict` biết tạo lớp con nào: `"type": "real_estate"`.
- Đối tượng tham chiếu tới đối tượng khác bằng **mã**, không lồng nguyên đối tượng vào: hồ sơ lưu `"customer_id": "KH0001"`.

---

## 9. Sự kiện (EventBus)

Tên sự kiện là hằng số trong `domain/common/events.py`. Không gõ chuỗi trực tiếp.

| Hằng số | Ai phát | Payload (dict) |
|---|---|---|
| `APPLICATION_APPROVED` | Hưng – `ApprovalService.approve()` | `{"app_id", "approved_by", "amount"}` |
| `APPLICATION_REJECTED` | Hưng – `ApprovalService.reject()` | `{"app_id", "rejected_by", "reason"}` |
| `LOAN_DISBURSED` | Hùng – `LoanService.disburse()` | `{"loan_id", "app_id", "amount"}` |
| `PAYMENT_RECEIVED` | Hùng – `PaymentService.collect()` | `{"loan_id", "payment_id", "amount"}` |
| `LOAN_OVERDUE` | Hùng – `OverdueService.scan()` | `{"loan_id", "days_overdue"}` |
| `LOAN_SETTLED` | Hùng – `PaymentService.settle()` | `{"loan_id"}` |

Thêm sự kiện mới thì bổ sung vào bảng này trước.

---

## 10. Docstring và comment

**Mỗi lớp** có docstring giải thích ý nghĩa từng thuộc tính (tiêu chí 2):

```python
class Installment:
    """Một kỳ trả nợ trong lịch trả nợ.

    Thuộc tính:
        no: số thứ tự kỳ, bắt đầu từ 1.
        due_date: ngày đến hạn phải trả.
        principal: số tiền gốc phải trả trong kỳ.
        interest: số tiền lãi phải trả trong kỳ.
        paid_principal / paid_interest: số đã trả thực tế.
        status: trạng thái kỳ (UNPAID / PARTIAL / PAID).
    """
```

**Hàm service** ghi rõ Use Case. **Hàm cài đặt quy tắc** ghi rõ mã BR:

```python
def collect(self, loan_id: str, amount: Decimal, as_of: date, teller: Employee) -> Payment:
    """UC07 – Thu nợ hàng tháng."""

def allocate(self, installments, as_of: date) -> None:
    """BR06 – Phân bổ theo thứ tự phạt → lãi → gốc, kỳ cũ trước."""
```

Comment giải thích **vì sao** làm vậy, không giải thích code đang làm gì (code đã tự nói lên điều đó).

---

## 11. Kiểm thử (pytest)

- Hưng viết trong `tests/test_origination.py` và `tests/test_common.py`. Hùng viết trong `tests/test_servicing.py`.
- Tên hàm test: `test_<mã>_<điều kiện>_<kết quả mong đợi>`, ví dụ `test_H01_customer_under_18_raises_error`, `test_T08_overdue_10_days_penalty_correct`.
- Mỗi test độc lập, không phụ thuộc thứ tự chạy.
- Test **không đọc/ghi vào `data/` thật**. Cần file thì dùng `tmp_path` của pytest.
- Test lỗi bằng `pytest.raises(TenException)`.
- Trước khi tạo Pull Request: chạy `pytest` và phải xanh hết.

---

## 12. Git

**Nhánh:**
- `main`: chỉ chứa bản ổn định, merge từ `dev` khi đạt mốc.
- `dev`: nơi ghép code.
- `feature/common-<việc>` (Hưng), `feature/ph1-<việc>` (Hưng), `feature/ph2-<việc>` (Hùng).

**Commit message:** `<loại>(<phạm vi>): <mô tả ngắn bằng tiếng Việt>`

| Loại | Khi nào |
|---|---|
| `feat` | Thêm chức năng |
| `fix` | Sửa lỗi |
| `test` | Thêm/sửa test |
| `refactor` | Sửa cấu trúc code, không đổi chức năng |
| `docs` | README, báo cáo, sơ đồ |

Ví dụ: `feat(ph2): thêm AnnuityMethod sinh lịch trả góp đều`, `fix(common): JsonRepository lưu Decimal sai kiểu`.

**Quy trình:**
1. Trước khi làm: `git checkout dev && git pull`.
2. Tạo nhánh mới từ `dev`, làm xong thì commit, rồi push.
3. Tạo Pull Request vào `dev`. **Người kia duyệt** rồi mới merge.
4. **Không commit thẳng** vào `main` hoặc `dev`.
5. Mỗi người tự commit từ máy và tài khoản của mình.

**Riêng với phần dùng chung (`domain/common/`, `repositories/`, `config/`, `app/config.py`):**
- Thêm mới (một exception, một sự kiện): được, ghi rõ trong mô tả PR.
- Sửa hoặc xoá thứ đã có (đổi tên hàm, đổi tham số, đổi khoá JSON): **phải báo người kia trước**.

---

## 13. Định dạng code

- Thụt lề 4 dấu cách. Không dùng tab.
- Độ dài dòng tối đa 100 ký tự.
- Chạy `black --line-length 100 .` trước khi commit.
- Mỗi file chứa **một lớp chính**. Các lớp con nhỏ của cùng một lớp cha được để chung file (ví dụ `RealEstate`, `Vehicle`, `SavingsDeposit` chung với `Collateral` trong `collateral.py`).
