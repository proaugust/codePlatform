# 数据库（内存仓储模型）

> 说明：当前工程为内存仓储实现，以下以关系表形式描述逻辑结构，字段与 Go model 一一对应。

## 表：users
| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | int64 | 主键，自增 | 用户 ID |
| name | string | 非空，长度 1-50 | 姓名 |
| age | int | 非空，范围 0-150 | 年龄 |
| email | string | 可空，唯一，格式校验 | 邮箱 |
| phone | string | 可空，长度 ≤20 | 电话 |
| created_at | time | 非空 | 创建时间 |
| updated_at | time | 非空 | 更新时间 |

## 表：books
| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | int64 | 主键，自增 | 图书 ID |
| title | string | 非空 | 书名 |
| author | string | 非空 | 作者 |
| stock | int | 非空，≥0 | 库存 |
| borrower_id | int64 | 可空，外键 → users.id | 当前借阅人，空表示未借出 |
| created_at | time | 非空 | 创建时间 |
| updated_at | time | 非空 | 更新时间 |

## 关系
- books.borrower_id → users.id，多对一；一个用户可借多本图书，一本图书同一时刻仅一个借阅人。
- 用户删除时需先归还其名下所有图书（业务约束，由 Service 层校验）。
