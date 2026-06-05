# 电影数据分析与推荐系统 (Movie Recommender)

基于协同过滤与内容推荐的智能电影推荐平台。爬取 TMDB 电影数据，建立个人评分系统，基于用户偏好进行电影推荐。

## 项目介绍

本系统实现了完整的电影推荐流程：

1. **网络编程**：通过 TMDB API 爬取电影数据（支持搜索、热门排行、高分列表）
2. **字典/列表管理**：管理电影信息与用户评分记录
3. **正则表达式清洗**：清洗和提取电影标题、年份、评分、类型、导演等信息
4. **OOP 设计**：Movie 类、User 类、Recommender 类，使用 `@dataclass` 清晰封装
5. **SQLite 存储**：持久化存储电影、用户、评分数据，支持 CRUD 操作
6. **推荐算法封装**：基于内容的推荐 + 余弦相似度协同过滤推荐
7. **matplotlib 可视化**：评分分布直方图、类型偏好柱状图、类型分布饼图
8. **numpy 矩阵运算**：构建用户-电影评分矩阵，计算统计分析
9. **Flask Web 界面**：完整的 Web 交互界面展示推荐结果

## 安装与运行

### 环境要求

- Python 3.8+
- pip

### 安装依赖

```bash
pip install -r requirements.txt
```

### 设置 TMDB API Key（可选）

本项目内置示例电影数据，无需 API Key 也可直接运行。如需爬取在线数据：

1. 访问 [https://www.themoviedb.org/settings/api](https://www.themoviedb.org/settings/api) 注册并获取 API Key
2. 设置环境变量：

```bash
# Windows PowerShell
$env:TMDB_API_KEY="your_api_key"

# Linux / macOS
export TMDB_API_KEY="your_api_key"
```

### 运行系统

```bash
python run.py
```

打开浏览器访问 **http://127.0.0.1:5000**

## 功能截图

### 首页
显示系统概览信息：电影数量、用户数量、评分数量

### 电影库
浏览所有电影，包括标题、年份、类型标签、导演、评分

### 用户管理
添加用户，查看用户列表

### 用户详情与推荐
- 查看用户已评分电影列表
- 提交新评分
- 切换**协同过滤** / **基于内容**两种推荐模式
- 查看推荐结果（含预测评分）
- 查看评分分布直方图与类型偏好柱状图

### 数据统计
- 评分矩阵统计（总评分数、平均分、标准差、矩阵密度等）
- 电影类型分布饼图

## 项目结构

```
Python_Lesson_Movies_Recomend/
├── README.md               # 项目文档
├── requirements.txt        # 依赖列表
├── run.py                  # 启动入口
├── .gitignore
├── src/
│   ├── __init__.py
│   ├── models.py           # Movie、User、Recommender 类 (OOP)
│   ├── database.py         # SQLite 数据库操作
│   ├── crawler.py          # TMDB API 爬虫
│   ├── cleaner.py          # 正则表达式清洗
│   ├── recommender.py      # 推荐算法 (协同过滤 + numpy 矩阵)
│   ├── visualize.py        # matplotlib 可视化
│   └── app.py              # Flask Web 应用
├── templates/
│   ├── index.html          # 首页
│   ├── movies.html         # 电影库页
│   ├── users.html          # 用户管理页
│   ├── user_detail.html    # 用户详情与推荐页
│   └── stats.html          # 数据统计页
├── data/                   # SQLite 数据库 (运行时生成)
└── static/charts/          # 可视化图表 (运行时生成)
```

## 技术栈

| 技术 | 用途 |
|------|------|
| requests | HTTP 请求 / TMDB API 爬虫 |
| re | 正则表达式数据清洗 |
| dataclasses | OOP 类设计 |
| sqlite3 | 数据持久化 |
| numpy | 评分矩阵运算、余弦相似度 |
| matplotlib | 数据可视化 |
| Flask | Web 界面 |

## 作者

- 张三 - 系统架构、OOP 设计、爬虫、可视化
- 李四 - 数据库、数据清洗、推荐算法、Web 界面
