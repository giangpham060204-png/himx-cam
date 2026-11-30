# Hướng dẫn xem: markers → object

Tài liệu này giải thích toàn bộ demo từ A đến Z: chạy cái gì, xem cái gì,
từng con số nghĩa là gì, và vì sao có bốn phương pháp chứ không phải một.

## 1. Demo trả lời câu hỏi gì

> Từ các marker nhìn thấy trong ảnh camera, ta dựng được bề mặt 3D của vật
> đến mức nào — khi chỉ có một view, không CT, không CAD?

Câu trả lời ngắn: **hai toạ độ đến từ ảnh, toạ độ thứ ba (độ sâu) thì không.**
Demo đo đúng cái thiếu đó và so bốn cách xử lý nó.

## 2. Chạy

```bash
cd /home/commongdc/projects/himx-cam
object-visualization/markers-to-object/run_demo.sh
```

Khoảng 30–60 giây. Không cài gì thêm: `numpy` + `cv2` có trong `.venv`,
`vtk` có trong Slicer. Kết quả nằm trong `out/`.

Chạy từng bước nếu muốn xem giữa chừng:

```bash
.venv/bin/python object-visualization/markers-to-object/make_scene.py
.venv/bin/python object-visualization/markers-to-object/find_markers.py
DISPLAY=:100 ~/Downloads/Slicer-5.12.3-linux-amd64/Slicer --no-splash \
  --python-script object-visualization/markers-to-object/rebuild.py
.venv/bin/python object-visualization/markers-to-object/plot_results.py
```

## 3. Xem từng file

| File | Xem bằng | Nội dung |
|---|---|---|
| `out/scene.png` | ảnh | ảnh đầu vào: 4 ô vuông trắng = plate, 73 nốt tròn = marker trên liver |
| `out/truth.json` | editor / `python -m json.tool` | toạ độ 3D thật của từng marker + pixel thật |
| `out/measured.json` | editor | pixel detect được, `(x,y)` map ra từ plate, và toạ độ thật để so |
| `out/summary.txt` | `cat` | bảng kết quả dạng chữ |
| `out/metrics.json` | editor | cùng số đó ở dạng máy đọc |
| `out/*.stl` | Slicer | bốn mesh |
| `out/view-*.png` | ảnh | từng Slicer 3D view riêng |
| `out/slicer-3d.png` | ảnh | montage 2×2 — ảnh chính để gửi client |
| `out/comparison.png` | ảnh | cùng dữ liệu, vẽ bằng matplotlib |

### Mở STL trong Slicer

1. Mở Slicer.
2. Kéo file `.stl` vào cửa sổ, hoặc `File → Add Data`.
3. Trong module **Models**: đổi màu, độ mờ, và bật **Surface with edges**
   để thấy lưới tam giác.
4. Chuột trái xoay, chuột phải zoom, chuột giữa pan.

### Xem nhanh bằng lệnh

```bash
cat object-visualization/markers-to-object/out/summary.txt
.venv/bin/python -m json.tool object-visualization/markers-to-object/out/metrics.json
```

## 4. Vì sao có bốn phương pháp

Bốn cách là bốn mức **giả định** khác nhau, xếp từ ít đến nhiều:

| Cách | Giả định | Trả lời câu hỏi |
|---|---|---|
| `flat` | không giả định gì | một view đo được gì nếu không có depth? |
| `hull` | vật lồi | cái gì chắc chắn đúng mà không cần thêm thông tin? |
| `alpha` | vật chỉ cong ở nơi có điểm | điểm dày thêm được bao nhiêu? |
| `hoppe` | bề mặt mượt và kín | một prior mượt bịa ra cái gì? |

Vì sao **hull** có mặt: nó là phương pháp rẻ nhất luôn cho mặt kín, là mốc
so sánh, và chính là thứ SlicerIGT `MarkupsToModel` dùng (`vtkDelaunay3D`).
Nó cho biết **trần trên**: mọi bề mặt thật đều nằm trong bao lồi này. Cái
giá là mọi chỗ lõm bị lấp — với liver là rốn gan và notch.

Vì sao **alpha**: cùng thuật toán Delaunay nhưng chỉ giữ tứ diện có bán kính
mặt cầu ngoại tiếp ≤ alpha. Alpha lớn → gần hull; nhỏ → nhiều lỗ. Nó trả lời
câu "cần bao nhiêu điểm để giữ được chỗ lõm".

Vì sao **hoppe**: đây là cách duy nhất tạo mặt mượt, kín, bám điểm. Nó cũng
là cách dễ bịa nhất: chỗ điểm thưa thì gấp nếp, và nó tự đóng luôn phần đáy
không ai nhìn thấy.

Vì sao **flat**: để có mốc. Không có nó, người xem dễ tưởng hull/alpha/hoppe
là "gần đúng"; có nó thì thấy rõ một view đơn thuần sai bằng đúng chiều cao
vật thể.

## 5. Từng con số

- **plate homography residual** — map 4 ô vuông plate sang mm rồi so ngược
  lại. 0.000 mm vì 4 điểm khớp chính xác. Nếu số này lớn, ảnh và file plate
  không tả cùng một tấm plate.
- **single-view (x, y) error** — sai số **ngang** khi chỉ có một view. Nó
  không phải sai số độ cao. Điểm càng cao và càng xa tâm thì càng lệch, theo
  `r · z / (500 − z)`.
- **mean |d|** — lấy 400 điểm ngẫu nhiên trên bề mặt liver thật, đo khoảng
  cách tới mesh, lấy trung bình. Đơn vị mm.
- **max |d|** — điểm tệ nhất trong 400 điểm đó. Thường rơi vào notch (hull)
  hoặc mép lỗ (alpha).
- **verts / tris** — số đỉnh và tam giác. `hull` ít đỉnh vì chỉ điểm trên
  bao lồi còn lại; `hoppe` nhiều vì nó lấy mẫu lại trên lưới.

Điểm phải nhớ: **không đo tại chính các marker.** Mesh nào cũng đi qua
marker, nên đo ở đó luôn ra 0. Phải đo ở giữa các marker mới biết phương
pháp có bịa hay không.

## 6. Đọc kết quả hiện tại

```
single-view (x, y): 1.12 mm mean, 2.46 mm max
hull   1.79 mm mean,  8.62 mm max
alpha  1.13 mm mean, 13.64 mm max
hoppe  0.79 mm mean,  7.17 mm max
flat  21.18 mm mean, 33.97 mm max
```

- `flat` 21 mm = chiều cao trung bình của liver. Đây là "không có depth".
- `hull` max 8.6 mm = notch bị lấp. Mean nhỏ vì phần lớn liver lồi.
- `alpha` mean thấp hơn hull nhưng max cao hơn: giữ được notch, nhưng để lỗ.
- `hoppe` mean thấp nhất, hình xấu nhất: bám điểm rất sát, gấp nếp ở chỗ
  trống, và đóng đáy. **Mean thấp không có nghĩa là shape tốt.**

## 7. Tự kiểm tra

- Đổi mật độ marker trong `liver.py` (`markers(spacing=..., minimum=...)`),
  chạy lại, xem `alpha` và `hoppe` đổi thế nào.
- Thêm phương pháp: viết hàm nhận `N×3` points trả `vtkPolyData`, đăng ký
  trong `METHODS` của `rebuild.py`. Bảng và ảnh tự cập nhật.
- Đổi vật: sửa `liver.py` (hàm `inside`/`height`). Mọi thứ khác giữ nguyên.

## 8. Giới hạn

- Liver là **mock** (hai ellipse + rãnh), không phải giải phẫu.
- Scene tổng hợp; camera là pinhole lý tưởng.
- Demo chứng minh pipeline và cái giá của thiếu depth, **không** chứng minh
  độ chính xác trên mô thật.
- Muốn dùng ảnh thật: thay `scene.png` bằng ảnh camera và `marker-plate.json`
  thật; phần còn lại giữ nguyên.
