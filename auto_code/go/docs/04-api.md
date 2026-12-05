# 接口清单

> 统一响应格式沿用现有 response 封装：成功 {code:0,message:"ok",data:...}；错误 {code:非0,message:"..."}。

## 健康检查
- GET /health：返回 {status:"ok"}。

## 用户
- GET /api/users：查询用户列表，支持可选 query 参数 name（模糊匹配）。响应 data 为用户数组。
- POST /api/users：创建用户。请求字段 name、age、email、phone。
- GET /api/users/{id}：查询单个用户。
- PUT /api/users/{id}：更新用户。请求字段 name、age、email、phone。
- DELETE /api/users/{id}：删除用户；若用户名下仍有图书则返回 409。
- GET /api/users/{id}/books：查询该用户当前所借图书列表。
- POST /api/users/{id}/books：为用户借出图书。请求字段 book_id。
- DELETE /api/users/{id}/books/{bookId}：归还图书（清空 borrower_id）。

## 图书
- GET /api/books：图书列表，响应含 borrower_id 与 borrower_name。
- POST /api/books：创建图书。
- GET /api/books/{id}：图书详情。
- PUT /api/books/{id}：更新图书。
- DELETE /api/books/{id}：删除图书。
- PATCH /api/books/{id}/stock：调整库存。
- GET /api/books/{id}/borrower：查询图书当前借阅人信息。

## 错误码
- 400：参数缺失或格式错误。
- 404：用户或图书不存在。
- 409：删除有借阅图书的用户、图书已被借出、重复借阅。
- 500：内部错误。
