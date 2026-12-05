# 变更报告（Review）

- 语言：`go`
- 模式：从零生成
- 方案摘要：在现有 Go net/http 分层工程上增量补齐用户 CRUD 前端界面（共用 Vue），并建立人员-图书借阅关联（借出/归还、用户所借图书、图书借阅人双向查询），保留 GET /health。
- 生成文件数：10
- 校验通过：是
- 修复次数：0

## 端点

- `GET /health` — 健康检查，返回 JSON status=ok
- `GET /api/users` — 用户列表，支持 name 模糊查询
- `POST /api/users` — 创建用户（name、age、email、phone）
- `GET /api/users/{id}` — 用户详情
- `PUT /api/users/{id}` — 更新用户
- `DELETE /api/users/{id}` — 删除用户，仍有借阅图书返回 409
- `GET /api/users/{id}/books` — 查询该用户当前所借图书列表
- `POST /api/users/{id}/books` — 为用户借出图书，请求 book_id
- `DELETE /api/users/{id}/books/{bookId}` — 归还图书，清空 borrower_id
- `GET /api/books` — 图书列表，含 borrower_id 与 borrower_name
- `POST /api/books` — 创建图书
- `GET /api/books/{id}` — 图书详情
- `PUT /api/books/{id}` — 更新图书
- `DELETE /api/books/{id}` — 删除图书
- `PATCH /api/books/{id}/stock` — 调整库存
- `GET /api/books/{id}/borrower` — 查询图书当前借阅人信息

## 文件清单

- `internal/model/book.go`
- `internal/repository/book_repository.go`
- `internal/repository/user_repository.go`
- `internal/service/errors.go`
- `internal/service/user_service.go`
- `internal/service/book_service.go`
- `internal/handler/response.go`
- `internal/handler/book_handler.go`
- `internal/handler/user_handler.go`
- `main.go`

## 配套 Vue 前端

- 状态：已生成
- 目录：`D:\code\py\demo\codePlatform\auto_code\frontend`
- 端口：`5175`
- 文件数：6
- 启动：`cd frontend && npm install && npm run dev`
