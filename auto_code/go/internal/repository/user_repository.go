package repository

import (
	"sort"
	"sync"
	"time"

	"example.com/autocode/internal/model"
)

type UserRepository struct {
	mu         sync.RWMutex
	users      map[int64]*model.User
	emailIndex map[string]int64
	nextID     int64
}

func NewUserRepository() *UserRepository {
	return &UserRepository{
		users:      make(map[int64]*model.User),
		emailIndex: make(map[string]int64),
		nextID:     1,
	}
}

func (r *UserRepository) List() []*model.User {
	r.mu.RLock()
	defer r.mu.RUnlock()
	out := make([]*model.User, 0, len(r.users))
	for _, u := range r.users {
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

func (r *UserRepository) EmailExists(email string, excludeID int64) bool {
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
	existing.Email = u.Email
	existing.Phone = u.Phone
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
	return true
}
