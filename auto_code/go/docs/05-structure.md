# 工程结构（go）

- 扫描根目录：`D:\code\py\demo\codePlatform\auto_code\go`
- 是否存在代码：是

## 构建（go.mod）

- 路径：`go.mod`
- module：`example.com/autocode`
- go：`1.22`

## 三层路径

### Handler

- `internal/handler/book_handler.go`
- `internal/handler/middleware.go`
- `internal/handler/response.go`
- `internal/handler/user_handler.go`

### Service

- `internal/service/book_service.go`
- `internal/service/errors.go`
- `internal/service/user_service.go`

### Repository

- `internal/repository/book_repository.go`
- `internal/repository/user_repository.go`

### 源码路径摘要

- `internal/handler/book_handler.go`
- `internal/handler/middleware.go`
- `internal/handler/response.go`
- `internal/handler/user_handler.go`
- `internal/model/book.go`
- `internal/model/user.go`
- `internal/repository/book_repository.go`
- `internal/repository/user_repository.go`
- `internal/service/book_service.go`
- `internal/service/errors.go`
- `internal/service/user_service.go`
- `main.go`

## API 面

- `* GET /health` — `internal/handler/book_handler.go`
- `* GET /api/books` — `internal/handler/book_handler.go`
- `* POST /api/books` — `internal/handler/book_handler.go`
- `* GET /api/books/{id}` — `internal/handler/book_handler.go`
- `* PUT /api/books/{id}` — `internal/handler/book_handler.go`
- `* DELETE /api/books/{id}` — `internal/handler/book_handler.go`
- `* PATCH /api/books/{id}/stock` — `internal/handler/book_handler.go`
- `* GET /api/books/{id}/borrower` — `internal/handler/book_handler.go`
- `GET /health` — `internal/handler/book_handler.go`
- `GET /api/books` — `internal/handler/book_handler.go`
- `POST /api/books` — `internal/handler/book_handler.go`
- `GET /api/books/{id}` — `internal/handler/book_handler.go`
- `PUT /api/books/{id}` — `internal/handler/book_handler.go`
- `DELETE /api/books/{id}` — `internal/handler/book_handler.go`
- `PATCH /api/books/{id}/stock` — `internal/handler/book_handler.go`
- `GET /api/books/{id}/borrower` — `internal/handler/book_handler.go`
- `* GET /api/users` — `internal/handler/user_handler.go`
- `* POST /api/users` — `internal/handler/user_handler.go`
- `* GET /api/users/{id}` — `internal/handler/user_handler.go`
- `* PUT /api/users/{id}` — `internal/handler/user_handler.go`
- `* DELETE /api/users/{id}` — `internal/handler/user_handler.go`
- `* GET /api/users/{id}/books` — `internal/handler/user_handler.go`
- `* POST /api/users/{id}/books` — `internal/handler/user_handler.go`
- `* DELETE /api/users/{id}/books/{bookId}` — `internal/handler/user_handler.go`
- `GET /api/users` — `internal/handler/user_handler.go`
- `POST /api/users` — `internal/handler/user_handler.go`
- `GET /api/users/{id}` — `internal/handler/user_handler.go`
- `PUT /api/users/{id}` — `internal/handler/user_handler.go`
- `DELETE /api/users/{id}` — `internal/handler/user_handler.go`
- `GET /api/users/{id}/books` — `internal/handler/user_handler.go`
- `POST /api/users/{id}/books` — `internal/handler/user_handler.go`
- `DELETE /api/users/{id}/books/{bookId}` — `internal/handler/user_handler.go`
