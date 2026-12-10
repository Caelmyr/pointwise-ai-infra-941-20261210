# 皮影描边台

## Python 3.11 本地直跑

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m shadowbench demo
PYTHONPATH=src python3 -m shadowbench fuzz --iterations 30 --seed 415
PYTHONPATH=src python3 -m shadowbench bench --iterations 20 --scale 16
```

描边台归档换衬试读、核对两侧叫名和正确数，按老师的手编清单领出皮影片。单片台压出一张描边，换衬台按贴签顺序压出两张，并记录各自独有的压点。演示使用临时档案，结束后自动清理。

## 在样例簿上接件

```sh
export PYTHONPATH=src
export SHADOW_STORE=/tmp/shadow-class.sqlite
python3 -m shadowbench stock
python3 -m shadowbench report quiet
python3 -m shadowbench report loop
python3 -m shadowbench materials loop mist
python3 -m shadowbench envelope sample_data/solo-order.json
python3 -m shadowbench labels demo-solo
python3 -m shadowbench sheet demo-solo fish fish-ready > /tmp/shadow-fish-ready.json
python3 -m shadowbench pull /tmp/shadow-fish-ready.json
python3 -m shadowbench print fish-ready
python3 -m shadowbench tray demo-solo
```

`sheet` 生成可模拟扫回的压力单。待补压可先用 `sample_data/fish-short.json`，再送上面的正常压力单。`alignment <回件号>` 可打印原件和回件的坐标叠图。`proof autumn` 打印样册，`index autumn` 查看场次及封套数。`bench` 按 `--scale` 扩大独立物理试读数，记录每轮 P95、滑单吞吐和内存峰值。

启动本地 HTTP 时运行 `python3 -m shadowbench serve --port 8080`，用 `/healthz` 确认就绪，用 `/routes` 查看入口。服务共享指定的 SQLite 文件。数据格式和错误约定见 [交接格式](docs/SPEC.md) 与 [数据流](docs/DESIGN.md)。

## 可选的本机容器

```sh
docker compose up --build -d
docker compose exec app python3 -m shadowbench stock
curl http://127.0.0.1:19770/healthz
docker compose down
```
