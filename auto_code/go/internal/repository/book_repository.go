package repository

import (
	"context"
	"errors"
	"sync"

	"example.com/autocode/internal/model"
)

var ErrNotFound = errors.New("book not found")

var ErrConflict = errors.New("conflict")

type BookRepository struct {
	mu     sync.RWMutex
	seq    int64
	books  map[int64]*model.Book
	byUser map[int64][]int64
}

func NewBookRepository() *BookRepository {
	return &BookRepository{
		books:  make(map[int64]*model.Book),
		byUser: make(map[int64][]int64),
	}
}

func (r *BookRepository) Close() {}

func cloneBook(b *model.Book) *model.Book {
	if b == nil {
		return nil
	}
	c := *b
	return &c
}

func ownerID(b *model.Book) int64 {
	if b == nil || b.OwnerUserID == nil {
		return 0
	}
	return *b.OwnerUserID
}

func borrowerID(b *model.Book) int64 {
	if b == nil || b.BorrowerID == nil {
		return 0
	}
	return *b.BorrowerID
}

func (r *BookRepository) List(ctx context.Context, ownerUserID int64) ([]*model.Book, error) {
	r.mu.RLock()
	defer r.mu.RUnlock()
	out := make([]*model.Book, 0, len(r.books))
	for _, b := range r.books {
		if ownerUserID > 0 && ownerID(b) != ownerUserID {
			continue
		}
		out = append(out, cloneBook(b))
	}
	return out, nil
}

func (r *BookRepository) ListByOwner(ctx context.Context, ownerUserID int64) ([]*model.Book, error) {
	return r.List(ctx, ownerUserID)
}

func (r *BookRepository) ListByUser(ctx context.Context, userID int64) ([]*model.Book, error) {
	r.mu.RLock()
	defer r.mu.RUnlock()
	ids := r.byUser[userID]
	out := make([]*model.Book, 0, len(ids))
	for _, id := range ids {
		if b, ok := r.books[id]; ok {
			out = append(out, cloneBook(b))
		}
	}
	return out, nil
}

func (r *BookRepository) ListByBorrower(ctx context.Context, userID int64) ([]*model.Book, error) {
	r.mu.RLock()
	defer r.mu.RUnlock()
	out := make([]*model.Book, 0)
	for _, b := range r.books {
		if borrowerID(b) == userID {
			out = append(out, cloneBook(b))
		}
	}
	return out, nil
}

func (r *BookRepository) Get(ctx context.Context, id int64) (*model.Book, error) {
	r.mu.RLock()
	defer r.mu.RUnlock()
	b, ok := r.books[id]
	if !ok {
		return nil, ErrNotFound
	}
	return cloneBook(b), nil
}

func (r *BookRepository) Create(ctx context.Context, title, author string, stock int) (*model.Book, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.seq++
	b := &model.Book{ID: r.seq, Title: title, Author: author, Stock: stock}
	r.books[b.ID] = b
	return cloneBook(b), nil
}

func (r *BookRepository) Update(ctx context.Context, id int64, title, author string, stock int) (*model.Book, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	b, ok := r.books[id]
	if !ok {
		return nil, ErrNotFound
	}
	b.Title = title
	b.Author = author
	b.Stock = stock
	return cloneBook(b), nil
}

func (r *BookRepository) SetStock(ctx context.Context, id int64, stock int) (*model.Book, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	b, ok := r.books[id]
	if !ok {
		return nil, ErrNotFound
	}
	b.Stock = stock
	return cloneBook(b), nil
}

func (r *BookRepository) Delete(ctx context.Context, id int64) error {
	r.mu.Lock()
	defer r.mu.Unlock()
	b, ok := r.books[id]
	if !ok {
		return ErrNotFound
	}
	if oid := ownerID(b); oid > 0 {
		r.removeFromUser(oid, id)
	}
	delete(r.books, id)
	return nil
}

func (r *BookRepository) SetOwner(ctx context.Context, bookID, userID int64) (*model.Book, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	b, ok := r.books[bookID]
	if !ok {
		return nil, ErrNotFound
	}
	cur := ownerID(b)
	if cur > 0 && cur != userID {
		return nil, ErrBookOwned
	}
	if cur == userID {
		return cloneBook(b), nil
	}
	if cur > 0 {
		r.removeFromUser(cur, bookID)
	}
	uid := userID
	b.OwnerUserID = &uid
	r.byUser[userID] = append(r.byUser[userID], bookID)
	return cloneBook(b), nil
}

func (r *BookRepository) ClearOwner(ctx context.Context, bookID, userID int64) (*model.Book, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	b, ok := r.books[bookID]
	if !ok {
		return nil, ErrNotFound
	}
	if ownerID(b) != userID {
		return nil, ErrNotOwned
	}
	b.OwnerUserID = nil
	r.removeFromUser(userID, bookID)
	return cloneBook(b), nil
}

func (r *BookRepository) SetBorrower(ctx context.Context, bookID, userID int64) (*model.Book, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	b, ok := r.books[bookID]
	if !ok {
		return nil, ErrNotFound
	}
	cur := borrowerID(b)
	if cur > 0 && cur != userID {
		return nil, ErrBookBorrowed
	}
	uid := userID
	b.BorrowerID = &uid
	return cloneBook(b), nil
}

func (r *BookRepository) ClearBorrower(ctx context.Context, bookID, userID int64) (*model.Book, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	b, ok := r.books[bookID]
	if !ok {
		return nil, ErrNotFound
	}
	if borrowerID(b) != userID {
		return nil, ErrNotBorrowed
	}
	b.BorrowerID = nil
	return cloneBook(b), nil
}

func (r *BookRepository) CountByUser(ctx context.Context, userID int64) int {
	r.mu.RLock()
	defer r.mu.RUnlock()
	return len(r.byUser[userID])
}

func (r *BookRepository) CountByBorrower(ctx context.Context, userID int64) int {
	r.mu.RLock()
	defer r.mu.RUnlock()
	n := 0
	for _, b := range r.books {
		if borrowerID(b) == userID {
			n++
		}
	}
	return n
}

func (r *BookRepository) removeFromUser(userID, bookID int64) {
	ids := r.byUser[userID]
	for i, id := range ids {
		if id == bookID {
			r.byUser[userID] = append(ids[:i], ids[i+1:]...)
			break
		}
	}
	if len(r.byUser[userID]) == 0 {
		delete(r.byUser, userID)
	}
}

var (
	ErrBookOwned    = errors.New("book already owned by another user")
	ErrNotOwned     = errors.New("book not owned by user")
	ErrBookBorrowed = errors.New("book already borrowed by another user")
	ErrNotBorrowed  = errors.New("book not borrowed by user")
)
