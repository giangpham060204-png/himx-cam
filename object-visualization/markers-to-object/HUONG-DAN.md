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
| `out/scene.png` | ảnh | ảnh đầu vào: 4 ô vuông trắng = plate, 52 nốt tròn = marker trên liver |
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

## 5. Chi tiết bốn thuật toán

### `flat` — Delaunay 2D trên mặt phẳng plate

Lấy `(x, y)` của mọi marker, gán `z = 0`, rồi nối tam giác bằng
`vtkDelaunay2D`. Tiêu chí Delaunay: mỗi tam giác có **đường tròn ngoại tiếp
không chứa điểm nào khác**. Đây không phải "dựng hình" — nó chỉ là cách nối
các điểm trên một mặt phẳng.

Vì sao có: đây là **đúng cái một view đo được**. Không thêm giả định nào.
Sai số của nó bằng đúng chiều cao vật, nên nó là mốc để so.

### `hull` — Delaunay 3D, alpha = 0

`vtkDelaunay3D` chia không gian thành **tứ diện** sao cho mặt cầu ngoại tiếp
mỗi tứ diện không chứa điểm nào khác. Với `alpha = 0`, giữ tất cả tứ diện;
biên của khối tứ diện chính là **bao lồi** của điểm.

`vtkDataSetSurfaceFilter` chỉ giữ các mặt tam giác nằm trên biên (mặt chỉ
thuộc một tứ diện). Vì thế số đỉnh ít hơn số marker: điểm nằm *bên trong*
bao lồi không còn trên bề mặt.

Vì sao lõm biến mất: một tập lồi chứa hai bờ của notch thì buộc phải chứa
đoạn thẳng nối chúng. Hull bắc cầu qua notch, đúng chỗ sai số max 8.6 mm.

```
thật:   \__/        hull:  \____/
```

### `alpha` — Delaunay 3D với bán kính alpha

Cùng phép chia tứ diện, nhưng **chỉ giữ tứ diện có bán kính mặt cầu ngoại
tiếp ≤ alpha**. Đây là định nghĩa alpha-shape của Edelsbrunner: tưởng tượng
lăn một quả cầu bán kính alpha qua các điểm; chỗ nào cầu không lọt vào thì
không có mặt.

Trong demo, `alpha = 2.5 × khoảng cách trung bình giữa các marker`
(7.64 mm × 2.5 ≈ **19.1 mm**). Notch rộng hơn 19 mm, nên tứ diện bắc qua
notch bị loại — notch được giữ. Nhưng ở mép, điểm thưa, các tứ diện lớn cũng
bị loại, để lại **lỗ và mép lởm chởm**. Vì vậy mean thấp (1.13) mà max cao
(13.64): điểm thật gần một lỗ sẽ đo tới mép lỗ.

Alpha nhỏ quá → mặt vụn; lớn quá → thành hull. Một tham số, hai kiểu sai.

### `hoppe` — mặt ẩn từ điểm rời

`vtkSurfaceReconstructionFilter` (Hoppe):

1. Với mỗi điểm, lấy 20 điểm gần nhất (mặc định của VTK).
2. Fit một mặt phẳng tiếp xúc bằng PCA → **pháp tuyến**.
3. Dựng **trường khoảng cách có dấu** trên lưới đều (sample spacing
   2.55 mm trong demo).
4. Cắt trường đó tại 0 bằng `vtkMarchingCubes` → tam giác.

Marching cubes đi qua từng ô 8 đỉnh của lưới, tìm chỗ giá trị đổi dấu, nội
suy tuyến tính để đặt đỉnh tam giác.

Sau đó `vtkWindowedSincPolyDataFilter` chạy 15 vòng, passband 0.1 để làm
phẳng bậc thang của lưới — "relax" chứ không phải làm mượt kiểu blur; nó
không kéo mặt đi quá một phần mm.

Vì sao nó đóng đáy: trường khoảng cách có giá trị ở **mọi nơi**, nên mặt 0
là một mặt kín bao quanh đám điểm, kể cả phía dưới không ai đo. Vì sao nó gấp
nếp: ở chỗ điểm thưa, các pháp tuyến ước lượng mâu thuẫn nhau, trường có
cực trị cục bộ → gợn.

`hoppe` cho mặt mượt nhất và mean thấp nhất, nhưng đó là vì nó **bịa** ở
những chỗ không có dữ liệu. Mean thấp không chứng minh shape đúng.

### Vì sao không có Poisson

Poisson reconstruction (Open3D/MeshLab) cho mặt đẹp hơn, nhưng không có
trong VTK của Slicer và phải cài thêm. `hoppe` là phương pháp dựng mặt ẩn
có sẵn, cùng ý tưởng: ước lượng pháp tuyến rồi lấy mức 0.

## 6. Từng con số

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
- **cover** — tỉ lệ 400 điểm thật nằm trong 1 mm của mesh. Cần số này vì
  khoảng cách thôi thì "tha" cho mặt bị rách: điểm gần mép lỗ vẫn có mesh
  ở gần. `hoppe` chỉ 71%, không phải 100%.
- **verts / tris** — số đỉnh và tam giác. `hull` ít đỉnh vì chỉ điểm trên
  bao lồi còn lại; `hoppe` nhiều vì nó lấy mẫu lại trên lưới.

Điểm phải nhớ: **không đo tại chính các marker.** Mesh nào cũng đi qua
marker, nên đo ở đó luôn ra 0. Phải đo ở giữa các marker mới biết phương
pháp có bịa hay không.

## 7. Đọc kết quả hiện tại

```
single-view (x, y): 1.09 mm mean, 2.21 mm max
hull   1.79 mm mean,  8.31 mm max
alpha  1.15 mm mean,  8.93 mm max
hoppe  0.81 mm mean,  8.21 mm max
flat  21.18 mm mean, 33.97 mm max
```

- `flat` 21 mm = chiều cao trung bình của liver. Đây là "không có depth".
- `hull` max 8.6 mm = notch bị lấp. Mean nhỏ vì phần lớn liver lồi.
- `alpha` mean thấp hơn hull nhưng max cao hơn: giữ được notch, nhưng để lỗ.
- `hoppe` mean thấp nhất, hình xấu nhất: bám điểm rất sát, gấp nếp ở chỗ
  trống, và đóng đáy. **Mean thấp không có nghĩa là shape tốt.**

## 8. Tự kiểm tra

- Đổi mật độ marker trong `liver.py` (`markers(spacing=..., minimum=...)`),
  chạy lại, xem `alpha` và `hoppe` đổi thế nào.
- Thêm phương pháp: viết hàm nhận `N×3` points trả `vtkPolyData`, đăng ký
  trong `METHODS` của `rebuild.py`. Bảng và ảnh tự cập nhật.
- Đổi vật: sửa `liver.py` (hàm `inside`/`height`). Mọi thứ khác giữ nguyên.

## 9. Gan thật (BodyParts3D)

Chạy:

```bash
object-visualization/markers-to-object/run_real.sh
```

Nó thay mock bằng bề mặt gan thật: bảy phân thuỳ Couinaud của **BodyParts3D
4.0** (DBCLS, CC BY 4.0 — xem `assets/ASSETS.md`), gộp lại, đặt mặt hoành
lên trên, thu về 110 mm bề ngang, rồi `mesh_prep.py` chiếu tia từ trên
xuống để lấy bề mặt nhìn thấy và đặt 83 marker.

| Bước | Số |
|---|---|
| footprint / chiều cao | 5.382 mm² / 83,5 mm |
| single-view (x, y) | 3,87 mm mean, 8,57 mm max |
| `hull` | 2,26 mm mean, 14,20 mm max, 52% cover |
| `alpha` | 1,19 mm mean, 9,35 mm max, 67% cover |
| `hoppe` | 0,89 mm mean, 7,64 mm max, 71% cover |
| `flat` | 48,26 mm mean, 83,53 mm max, 0% cover |

Đọc: gan thật cao 83,5 mm (mock chỉ 34), nên `flat` và lỗi một-view tăng
theo; rốn gan là một khe sâu nên `hull` bắc cầu tới 14 mm; `hoppe` bám điểm
nhưng gấp nếp trong khe, nơi marker thưa.

Mesh load vào Slicer như mọi model (kéo file `.obj`/`.vtp` vào cửa sổ). Đã
kiểm tra trên máy này: 62.669 đỉnh, 114.234 mặt.

## 10. Quét số marker (<100, >100, >200)

`sweep.py` chạy bốn phương pháp trên cùng gan với 70, 174, 278 marker, mỗi
bộ hai chế độ: `xyz` (điểm 3D thật) và `xy` (chỉ có vị trí trên mặt phẳng,
z = 0). 400 điểm chấm là giống nhau ở mọi dòng.

| marker | mode | hull | alpha | hoppe | flat |
|---|---|---|---|---|---|
| 70 (<100) | xyz | 2,69 / 48% | 1,69 / 57% | 1,16 / 57% | 49,85 / 0% |
| 174 (>100) | xyz | 2,59 / 56% | 0,77 / 81% | 0,48 / 86% | 49,83 / 0% |
| 278 (>200) | xyz | 2,54 / 64% | 0,42 / 90% | 0,35 / 94% | 49,83 / 0% |
| bất kỳ | xy | degenerate | degenerate | 49,83 / 0% | 49,83 / 0% |

Ô là `mean mm / cover`. Hai kết luận:

- **Không có z thì phương pháp không quan trọng**: mọi mặt xẹp về mặt phẳng
  plate, ~49,8 mm, 0% cover. Hull/alpha còn degenerate vì điểm đồng phẳng.
- **Có z thì thêm điểm giúp alpha và hoppe, không giúp hull**: hull đứng ở
  ~2,6 mm, cover chỉ 48 → 64%, vì rốn gan là chỗ lõm. Không có bao nhiêu
  marker cũng biến bao lồi thành lõm được.

Ảnh: `results/sweep/error-vs-count.png`.

## 11. Giới hạn

- Liver là **mock** (hai ellipse + rãnh), không phải giải phẫu.
- Scene tổng hợp; camera là pinhole lý tưởng.
- Demo chứng minh pipeline và cái giá của thiếu depth, **không** chứng minh
  độ chính xác trên mô thật.
- Muốn dùng ảnh thật: thay `scene.png` bằng ảnh camera và `marker-plate.json`
  thật; phần còn lại giữ nguyên.
