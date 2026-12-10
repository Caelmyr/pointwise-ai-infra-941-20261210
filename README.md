# 皮影描边台

## Python 3.11 本地直跑

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m shadowbench demo
PYTHONPATH=src python3 -m shadowbench fuzz --iterations 30 --seed 415
PYTHONPATH=src python3 -m shadowbench bench --iterations 20 --scale 16
```

描边台归档换衬试读、核对两侧叫名和正确数，按老师的手编清单领出皮影片。单片台压出一张描边，换衬台按贴签顺序压出两张，并记录各自独有的压点。演示使用临时档案，结束后自动清理。

## 错认核验与据证领样

两班即使准确率、各衬叫名数和按原纹分的正确性完全相同，换衬后的**方向偏差**仍可能不同。核验只认样册规定的首衬/次衬，以「灯台 + 试读号」配对：真值一致且两衬都有明确一致叫名的成对记录才入算；同号重抄与同侧一致的重复登记不增加票，落单、空报、同侧矛盾和真值冲突按原滑单号留在排除清单里。

对允许调换两衬的灯台，每个完整物理配对保留两个叫名，考察「两衬身份在各对内独立互换」时现有方向偏差有多罕见：

- 异叫配对按两种叫名的无序组合分桶；同叫名配对留在常规统计但不进比例。
- 桶 `b` 的净方向差为 `d_b`、有效异叫数为 `n_b`，灯台统计量 `T = Σ d_b²/n_b`。
- 精确枚举 `2^n` 种独立互换，取统计量至少与观察值一样大（含相等）的比例。
- 每灯台须有 8–24 对有效异叫且比例至多 `1/20` 才核准；固定灯台、不足/超出窗口、比例不够都保持待核并给出原因。
- 核准按灯台分别记账，缺证灯台或固定灯台不能借别处的证据凑数。

`envelope` 现在按据证发件：封套上每张卡的灯台必须在该场次已核准，否则整条订单拒收（退出码 2）且不写档案。回包里的 `evidence`（以及 `evidence` 命令）给出每张卡由哪些试读、哪些原滑单号支持。

## 两套同案操作步骤（可从干净档案复跑）

两套路都先做同一份核验，再分别走单片台与换衬台。把 `SHADOW_STORE` 指到各自独立的 SQLite 文件即可互不干扰。

### 共同起步：装档与核验

```sh
export PYTHONPATH=src
export SHADOW_STORE=/tmp/shadow-route.sqlite
rm -f "$SHADOW_STORE"
python3 -m shadowbench stock                       # 装入 quiet、loop 两份登记
python3 -m shadowbench report quiet                # 保留的统计：准确率、混淆、成对正确性
python3 -m shadowbench report loop                 # 同结构外加 verification 块
python3 -m shadowbench verify loop                 # 各灯台可核准范围/方向/有效支持/排除/滑单索引
python3 -m shadowbench materials loop mist         # 方向台账与按原纹面板，含同一核验块
```

样例数据里 `loop` 的 mist 灯台有 12 对有效异叫、4 对同叫，精确比例 `1/512 ≤ 1/20`，状态 `approved`；`quiet` 的边际统计与它完全相同但净方向差全为 0，比例 `1`，状态 `pending`（原因 `direction-not-rare`）；fixed 灯台原因 `fixed-lamp`。

### 路线甲：原样描边课（trace 单片，一种纹样压一张原样拓片）

```sh
export SHADOW_STORE=/tmp/shadow-route-a.sqlite
python3 -m shadowbench stock >/dev/null
python3 -m shadowbench envelope sample_data/solo-order.json   # 回包 evidence 列出每卡支持滑单
python3 -m shadowbench evidence demo-solo                     # 随时回看哪张登记条支持发件
python3 -m shadowbench labels demo-solo
for card in fish leaf bird; do
  python3 -m shadowbench sheet demo-solo "$card" "a-$card" > "/tmp/pull-$card.json"
  python3 -m shadowbench pull "/tmp/pull-$card.json"          # 在 trace 台压回
done
python3 -m shadowbench tray demo-solo
python3 -m shadowbench print a-fish                           # 单片原样拓片
python3 -m shadowbench receipt a-fish                         # 重开后读回该卡压力单
```

### 路线乙：换衬排练课（changeover 双面联片，每对异叫各一张、按换衬顺序压两面）

```sh
export SHADOW_STORE=/tmp/shadow-route-b.sqlite
python3 -m shadowbench stock >/dev/null
python3 -m shadowbench envelope sample_data/flip-order.json
python3 -m shadowbench evidence demo-flip
python3 -m shadowbench labels demo-flip
for card in fish-leaf leaf-bird bird-fish; do
  python3 -m shadowbench sheet demo-flip "$card" "b-$card" > "/tmp/pull-$card.json"
  python3 -m shadowbench pull "/tmp/pull-$card.json"          # changeover 台按首衬→次衬压两面
done
python3 -m shadowbench tray demo-flip
python3 -m shadowbench print b-fish-leaf                      # 前后两面及各自独有压点
python3 -m shadowbench receipt b-fish-leaf
```

任一路线里把订单的 `scene` 改成未核准场次（如 `quiet`）都会被挡下；原手编订单字段与压力单格式不变。

## 独立描边台：按封套具体片面压点复核

只看点数会放过坏纸（`sample_data/fish-shifted.json` 仍是三个点，却把必需点 `[2,1]` 挪到了 `[0,0]`）。台站改为以**该封套发出的具体片面压点**为准：每一面都必须覆盖全部必需位置，网格内的额外点允许；双面台按各自衬面独立核对，两面的点不混算。缺哪个面、哪个点写在 `missing_marks`，纸件保持 `held` 留在托盘，不出描边/双面产物。

```sh
export SHADOW_STORE=/tmp/shadow-trace.sqlite
python3 -m shadowbench stock >/dev/null
python3 -m shadowbench envelope sample_data/solo-order.json >/dev/null
python3 -m shadowbench pull sample_data/fish-shifted.json     # held：记录 white 面缺 [2,1]
python3 -m shadowbench pull sample_data/fish-short.json       # held：同样给出缺点明细
python3 -m shadowbench tray demo-solo                         # 卡位仍是 held，无产物
python3 -m shadowbench sheet demo-solo fish fish-ready > /tmp/fish-ready.json
python3 -m shadowbench pull /tmp/fish-ready.json              # 补压单覆盖全部必需点 -> pressed
python3 -m shadowbench tray demo-solo                         # 同卡正常出件
python3 -m shadowbench receipt wrong-fish                     # 重开仍可读回错位尝试
python3 -m shadowbench receipt fish-ready                     # 以及补压回件
python3 -m shadowbench alignment wrong-fish                   # 原件与回件坐标叠图
```

## 其他入口

`sheet` 生成可模拟扫回的压力单。`alignment <回件号>` 可打印原件和回件的坐标叠图。`proof autumn` 打印样册，`index autumn` 查看场次及封套数。`bench` 按 `--scale` 扩大独立物理试读数，记录每轮 P95、滑单吞吐和内存峰值。

启动本地 HTTP 时运行 `python3 -m shadowbench serve --port 8080`，用 `/healthz` 确认就绪，用 `/routes` 查看入口（含 `GET /verify/{scene}` 与 `GET /evidence/{envelope}`）。服务共享指定的 SQLite 文件。数据格式和错误约定见 [交接格式](docs/SPEC.md) 与 [数据流](docs/DESIGN.md)。

## 可选的本机容器

```sh
docker compose up --build -d
docker compose exec app python3 -m shadowbench stock
curl http://127.0.0.1:19770/healthz
docker compose down
```
