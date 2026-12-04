# 数据存储设计（内存实现，等价表结构）

## 表：users

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | int64 | 主键，自增，只读 | 用户唯一标识 |
| name | string | 非空，长度 1-50 | 姓名 |
| age | int | 非空，范围 0-150 | 年龄 |
| email | string | 非空，唯一，邮箱格式 | 邮箱 |
| phone | string | 可空，长度 ≤20 | 手机号 |
| status | int | 非空，取值 0/1，默认 1 | 0 禁用，1 启用 |
| created_at | time.Time | 非空，创建时写入 | 创建时间（RFC3339） |
| updated_at | time.Time | 非空，更新时刷新 | 更新时间（RFC3339） |

## 关系
- 单表，无外键关联。

## 索引（内存等价）
- 主键索引：`map[int64]*User`。
- 唯一索引：`emailIndex map[string]int64`，新增/更新时校验邮箱唯一。

## 说明
- 本期无持久化，进程重启数据清空；后续可替换为 SQLite/MySQL 而不改上层接口。
