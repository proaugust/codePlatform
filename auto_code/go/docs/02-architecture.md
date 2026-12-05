# 架构

## 分层
- Handler 层：路由注册、参数解析、CORS 与统一响应封装（internal/handler）。
- Service 层：业务校验（用户存在性、图书可借状态、重复借阅校验），错误映射（internal/service）。
- Repository 层：内存数据访问，提供用户与图书的增删改查及关联查询（internal/repository）。
- Model 层：User、Book 结构体，Book 含 BorrowerID 字段（internal/model）。

## 模块
- 用户模块：用户 CRUD、用户所借图书查询、借出/归还操作。
- 图书模块：图书 CRUD、借阅人信息查询（已有接口保留）。
- 健康检查：GET /health。
- 静态前端：/ 提供用户管理页面（HTML+JS），通过 fetch 调用 /api 接口。

## 技术选型
- 语言：Go 1.22，标准库 net/http。
- 路由：http.ServeMux，路径参数通过 r.PathValue 解析。
- 数据：内存仓储（map + 互斥锁），进程重启数据重置。
- 前端：原生 HTML/CSS/JavaScript，无框架。

## 部署
- 单二进制启动，监听 8072 端口。
- 静态资源通过 http.FileServer 挂载到根路径。
- CORS 中间件允许 http://localhost:5173 与 http://localhost:5174。
