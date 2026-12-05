package repository

import (
	"sort"
	"strings"
	"sync"
	"time"

	"example.com/autocode/internal/model"
)

type UserRepository struct {
	mu         sync.RWMutex
	users      map[int64]*model.User
	emailIndex map[string]int64
	borrows    map[int64]*model.BorrowRecord
	nextID     int64
	nextBorrow int64
}

func NewUserRepository() *UserRepository {
	return &UserRepository{
		users:      make(map[int64]*model.User),
		emailIndex: make(map[string]int64),
		borrows:    make(map[int64]*model.BorrowRecord),
		nextID:     1,
		nextBorrow: 1,
	}
}

func (r *UserRepository) List(keyword, status string) []*model.User {
	r.mu.RLock()
	defer r.mu.RUnlock()
	kw := strings.ToLower(strings.TrimSpace(keyword))
	out := make([]*model.User, 0, len(r.users))
	for _, u := range r.users {
		if kw != "" && !strings.Contains(strings.ToLower(u.Name), kw) {
			continue
		}
		if status != "" && u.Status != status {
			continue
		}
		cp := *u
		out = append(out, &cp)
	}
	sort.Slice(out, func(i, j int) bool { return out[i].ID < out[j].ID })
	return out
}

func (r *UserRepository) GetByID(id int64) (*model.User, bool) {
	r.mu.RLock()
	defer r.mu.RUnlock()
	u, ok := r.users[id]
	if !ok {
		return nil, false
	}
	cp := *u
	return &cp, true
}

func (r *UserRepository) Exists(id int64) bool {
	r.mu.RLock()
	defer r.mu.RUnlock()
	_, ok := r.users[id]
	return ok
}

func (r *UserRepository) EmailExists(email string, excludeID int64) bool {
	if email == "" {
		return false
	}
	r.mu.RLock()
	defer r.mu.RUnlock()
	id, ok := r.emailIndex[email]
	if !ok {
		return false
	}
	return id != excludeID
}

func (r *UserRepository) Create(u *model.User) *model.User {
	r.mu.Lock()
	defer r.mu.Unlock()
	now := time.Now().UTC()
	cp := *u
	cp.ID = r.nextID
	r.nextID++
	cp.CreatedAt = now
	cp.UpdatedAt = now
	r.users[cp.ID] = &cp
	if cp.Email != "" {
		r.emailIndex[cp.Email] = cp.ID
	}
	res := cp
	return &res
}

func (r *UserRepository) Update(id int64, u *model.User) (*model.User, bool) {
	r.mu.Lock()
	defer r.mu.Unlock()
	existing, ok := r.users[id]
	if !ok {
		return nil, false
	}
	if existing.Email != "" && existing.Email != u.Email {
		delete(r.emailIndex, existing.Email)
	}
	existing.Name = u.Name
	existing.Age = u.Age
	existing.Gender = u.Gender
	existing.Phone = u.Phone
	existing.Email = u.Email
	existing.Status = u.Status
	existing.UpdatedAt = time.Now().UTC()
	if existing.Email != "" {
		r.emailIndex[existing.Email] = existing.ID
	}
	cp := *existing
	return &cp, true
}

func (r *UserRepository) Delete(id int64) bool {
	r.mu.Lock()
	defer r.mu.Unlock()
	u, ok := r.users[id]
	if !ok {
		return false
	}
	if u.Email != "" {
		delete(r.emailIndex, u.Email)
	}
	delete(r.users, id)
	for bid, rec := range r.borrows {
		if rec.UserID == id {
			delete(r.borrows, bid)
		}
	}
	return true
}

func (r *UserRepository) ActiveBorrowsByUser(userID int64) []*model.BorrowRecord {
	r.mu.RLock()
	defer r.mu.RUnlock()
	out := make([]*model.BorrowRecord, 0)
	for _, rec := range r.borrows {
		if rec.UserID == userID && rec.ReturnedAt == nil {
			cp := *rec
			out = append(out, &cp)
		}
	}
	sort.Slice(out, func(i, j int) bool { return out[i].ID < out[j].ID })
	return out
}

func (r *UserRepository) ActiveBorrowsByUsers(userIDs []int64) map[int64][]*model.BorrowRecord {
	r.mu.RLock()
	defer r.mu.RUnlock()
	set := make(map[int64]struct{}, len(userIDs))
	for _, id := range userIDs {
		set[id] = struct{}{}
	}
	out := make(map[int64][]*model.BorrowRecord)
	for _, rec := range r.borrows {
		if rec.ReturnedAt != nil {
			continue
		}
		if _, ok := set[rec.UserID]; !ok {
			continue
		}
		cp := *rec
		out[rec.UserID] = append(out[rec.UserID], &cp)
	}
	return out
}

func (r *UserRepository) ActiveBorrowByBook(bookID int64) (*model.BorrowRecord, bool) {
	r.mu.RLock()
	defer r.mu.RUnlock()
	for _, rec := range r.borrows {
		if rec.BookID == bookID && rec.ReturnedAt == nil {
			cp := *rec
			return &cp, true
		}
	}
	return nil, false
}

func (r *UserRepository) HasActiveBorrowByUser(userID int64) bool {
	r.mu.RLock()
	defer r.mu.RUnlock()
	for _, rec := range r.borrows {
		if rec.UserID == userID && rec.ReturnedAt == nil {
			return true
		}
	}
	return false
}

func (r *UserRepository) CreateBorrow(userID, bookID int64) *model.BorrowRecord {
	r.mu.Lock()
	defer r.mu.Unlock()
	rec := &model.BorrowRecord{
		ID:         r.nextBorrow,
		UserID:     userID,
		BookID:     bookID,
		BorrowedAt: time.Now().UTC(),
	}
	r.nextBorrow++
	r.borrows[rec.ID] = rec
	cp := *rec
	return &cp
}

func (r *UserRepository) ReturnBorrow(userID, bookID int64) (*model.BorrowRecord, bool) {
	r.mu.Lock()
	defer r.mu.Unlock()
	for _, rec := range r.borrows {
		if rec.UserID == userID && rec.BookID == bookID && rec.ReturnedAt == nil {
			now := time.Now().UTC()
			rec.ReturnedAt = &now
			cp := *rec
			return &cp, true
		}
	}
	return nil, false
}
