# 样册、领样清单与回件字段

- 样册对象有 `book`, `width`, `height`, `glyphs`, `lamps`。纹样有 `key`, `label`, `marks`，坐标用 `[x,y]`。灯台有 `key`, `first`, `second`, `swappable`。本地网格边长为 2 至 32。
- `record <book> <file>` 接收含 `scene`, `book`, `reads` 的 JSON，或首行以 `scene`, `book` 开头、后续每行一条记录的 NDJSON。试读条目有 `slip`, `trial`, `lamp`, `backing`, `truth`, `call`。`call: null` 表示空叫，没有配成有效数时准确率字段为 `null`。同号同值可重抄，同号异值报错。`report` 和 `materials` 可重读两类结果。
- `envelope <file>` 接收 `envelope`, `scene`, `cards`。卡字段是 `number`, `lamp`, `style`, `glyphs`, `note`。`solo` 用一个纹样和单衬，`flip` 用两个不同纹样和灯台的顺序。`labels` 列出每个袋位及备料数。装封套前按场次做据证核验：卡上灯台未核准时整条订单拒收，不写档案，退出码 `2`。
- `verify <scene>` 逐灯台输出换衬核验：`window`（8–24 对有效异叫的可核准范围、异叫数、同叫数）、按无序叫名组合分桶的 `directions`（净方向差、`d²/n` 分项、两侧试读号）、精确统计量 `statistic`、互换配置数 `configurations`、含相等结果的精确比例 `p_value`、`status`（`approved`/`pending`）、`reasons`（`fixed-lamp`、`below-minimum`、`above-maximum`、`direction-not-rare`）、保留原滑单号的 `support` 与 `excluded`。同叫名配对不进比例；固定灯台没有 `p_value`。`report` 与 `materials` 保留原统计并附同一核验块。`evidence <envelope>` 逐卡给出核准状态、原因、支持试读号与原滑单索引。
- `pull <file>` 接收 `receipt`, `envelope`, `card`, `bench`, `impressions`。压片 `impressions` 保存 `backing`, `glyph`, `marks`，其中顺序和片面必须符合卡片。`trace` 台处理单片，`changeover` 台处理双片。受理时以封套发出的该片面具体压点做覆盖核验：每面必须覆盖全部必需点，网格内额外点允许，双面按衬面独立核对。`missing_marks` 列出每个缺点面的衬面、纹样和缺失坐标；有缺点即 `held` 留托盘且 `product` 为空。重送原回件号和原数据会准确读回既有回件。`tray` 读卡位与全部回件，`receipt` 读压片原始录入，`print` 打印已接收回件。
- HTTP 对应的 JSON 写入口是 `POST /book`, `POST /scene/{book}`, `POST /envelope`, `POST /pull`。读入口见 `/routes`（含 `GET /verify/{scene}`、`GET /evidence/{envelope}`）。非法输入返回 `400`，未知路由返回 `404`。CLI 的输入错误命令退出码为 `2`。
