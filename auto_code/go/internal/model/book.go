package model

type Book struct {
	ID           int64  `json:"id"`
	Title        string `json:"title"`
	Author       string `json:"author"`
	Stock        int    `json:"stock"`
	OwnerUserID  *int64 `json:"owner_user_id"`
	BorrowerID   *int64 `json:"borrower_id"`
	BorrowerName string `json:"borrower_name,omitempty"`
}

type BookRequest struct {
	Title  string `json:"title"`
	Author string `json:"author"`
	Stock  int    `json:"stock"`
}

type StockRequest struct {
	Stock *int `json:"stock"`
}

type Borrower struct {
	ID   int64  `json:"id"`
	Name string `json:"name"`
}
