# 外部资源登记（sources.md）— B1

> 规则：每个外部资源登记 URL / 仓库或包 / 版本或 commit / 许可证 / 访问日期；只读使用，不修改、不推送。

| 资源 | 类型 | 位置 / URL | 版本 / 日期 | 许可证 / 条款 | 用途 |
|---|---|---|---|---|---|
| 新浪行情列表接口 | 数据 | https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData | 访问 2026-12-31 | 公开接口，仅研究用 | 取 A 股当前快照（流通市值、代码、简称），构造股票池 |
| 腾讯月 K 接口（hfq） | 数据 | https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={symbol},month,,,260,hfq | 访问 2026-12-31（985 只成功） | 公开接口，仅研究用 | 后复权月线（开高低收量），用于 60 个价量因子 |
| Crossref REST API | 文献元数据 | https://api.crossref.org/works | 访问 2026-12-31 | API 条款 | 核验 1 条文献 DOI（harvey2016cross: 10.1093/rfs/hhv059） |
| Semantic Scholar Graph API | 文献元数据 | https://api.semanticscholar.org/graph/v1/paper/search | 访问 2026-12-31 | API 条款 | 核验 4 条文献 DOI（mclean2016does, sullivan1999data, steegen2016increasing, politis1994stationary） |
| 第二大脑（作者自有） | 本地档案 | github.com/1egend-A/Maths 的 第二大脑/ 目录（本地只读克隆 Maths_readonly/） | 2026-12-31 快照 | 作者自有 | 口径与规矩（lessons #1/#2/#9/#10 等）；只读 |
| Python 依赖 | 软件 | numpy 2.6.0, scipy 1.18.1, pandas 3.1.2, matplotlib 3.11.2, Python 3.13 | 2026-12-31 pip 安装 | BSD/MIT/PSF | 模拟、统计、绘图 |
| TeX Live 2026 | 软件 | 本机 d:/texlive/2026（xelatex, bibtex, pdftoppm） | 2026 | LPPL 等 | 编译论文 PDF 与页面目检 |

## 未使用 / 待登记
- 未下载任何第三方数据集或代码仓库；全部模拟数据由脚本自生成（种子 20261231）。
- 文献 DOI 核验受 API 限流影响，21 条未完成机器核验，清单见 05_记录/参考文献_核验表.md；投稿前须补核并在此登记。

## 第二轮追加（2026-12-31 晚）

| 资源 | 类型 | 位置 / URL | 版本 / 日期 | 许可证 / 条款 | 用途 |
|---|---|---|---|---|---|
| 腾讯月 K 备用域名 | 数据 | https://ifzq.gtimg.cn/appstock/app/fqkline/get?param={symbol},month,,,260,hfq | 访问 2026-12-31（4,577 只成功；主域名 web.ifzq.gtimg.cn 在第 ~3,200 次请求后返回 WAF 501） | 公开接口，仅研究用 | 全 A 股稳健性样本的月线（后复权） |
| 新浪 A 股全列表 | 数据 | https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData?node=hs_a | 访问 2026-12-31（5,225 只快照） | 公开接口 | universe_all.csv |
| OpenAlex API | 文献元数据 | https://api.openalex.org/works | 访问 2026-12-31 | API 条款 | 21 条 DOI 补核；Sheppard (1899) 卷期页与 DOI 10.1098/rsta.1899.0003 核验 |
| Sheppard (1899) | 文献 | Philosophical Transactions of the Royal Society A, 192, 101–167 | DOI 10.1098/rsta.1899.0003（OpenAlex 核验 2026-12-31） | 公共领域 | 命题 1 的符号相关恒等式引用 |
| baostock（尝试，未使用） | 软件 | pip 包 baostock（本机安装） | 2026-12-31 | 开源 | 作为腾讯/东财限流时的备选数据源测试；登录后查询挂起，未采用 |
