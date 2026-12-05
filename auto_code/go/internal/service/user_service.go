package service

import (
	"context"
	"regexp"
	"strings"
	"time"

	"example.com/autocode/internal/model"
	"example.com/autocode/internal/repository"
)

var (
	emailRe = regexp.MustCompile(`^[^@\s]+@[^@\s]+\.[^@\s]+$`)
	phoneRe = regexp.MustCompile(`^[0-9+\-]{6,20}$`)
)

type UserService struct {
	repo  *repository.UserRepository
	books *repository.BookRepository
}

func NewUserService(repo *repository.UserRepository, books *repository.BookRepository) *UserService {
	return &UserService{repo: repo, books: books}
}

func (s *UserService) List(keyword, status string) []*model.User {
	users := s.repo.List(keyword, status)
	out := make([]*model.User, 0, len(users))
	for _, u := range users {
		u.BookCount = s.books.CountByBorrower(nil, u.ID)
		out = append(out, u)
	}
	return out
}

func (s *UserService) Get(id int64) (*model.User, error) {
	if id <= 0 {
		return nil, ErrUserInvalidID
	}
	u, ok := s.repo.GetByID(id)
	if !ok {
		return nil, ErrUserNotFound
	}
	u.BookCount = s.books.CountByBorrower(nil, id)
	return u, nil
}

func (s *UserService) GetWithBooks(id int64) (*model.User, []*model.Book, error) {
	u, err := s.Get(id)
	if err != nil {
		return nil, nil, err
	}
	books, _ := s.books.ListByBorrower(nil, id)
	return u, books, nil
}

func (s *UserService) Create(req model.UserRequest) (*model.User, error) {
	status, err := validateUser(req)
	if err != nil {
		return nil, err
	}
	email := strings.TrimSpace(req.Email)
	if email != "" && s.repo.EmailExists(email, 0) {
		return nil, ErrUserEmailConflict
	}
	now := time.Now().UTC()
	u := &model.User{
		Name:      strings.TrimSpace(req.Name),
		Age:       req.Age,
		Gender:    normalizeGender(req.Gender),
		Email:     email,
		Phone:     strings.TrimSpace(req.Phone),
		Status:    status,
		CreatedAt: now,
		UpdatedAt: now,
	}
	return s.repo.Create(u), nil
}

func (s *UserService) Update(id int64, req model.UserRequest) (*model.User, error) {
	if id <= 0 {
		return nil, ErrUserInvalidID
	}
	status, err := validateUser(req)
	if err != nil {
		return nil, err
	}
	u, ok := s.repo.GetByID(id)
	if !ok {
		return nil, ErrUserNotFound
	}
	email := strings.TrimSpace(req.Email)
	if email != "" && s.repo.EmailExists(email, id) {
		return nil, ErrUserEmailConflict
	}
	u.Name = strings.TrimSpace(req.Name)
	u.Age = req.Age
	u.Gender = normalizeGender(req.Gender)
	u.Email = email
	u.Phone = strings.TrimSpace(req.Phone)
	u.Status = status
	u.UpdatedAt = time.Now().UTC()
	updated, ok := s.repo.Update(id, u)
	if !ok {
		return nil, ErrUserNotFound
	}
	return updated, nil
}

func (s *UserService) Delete(id int64) error {
	if id <= 0 {
		return ErrUserInvalidID
	}
	if s.books.CountByBorrower(nil, id) > 0 {
		return ErrUserHasBooks
	}
	if !s.repo.Delete(id) {
		return ErrUserNotFound
	}
	return nil
}

func (s *UserService) ListBooks(id int64) ([]*model.Book, error) {
	if id <= 0 {
		return nil, ErrUserInvalidID
	}
	if _, ok := s.repo.GetByID(id); !ok {
		return nil, ErrUserNotFound
	}
	return s.books.ListByBorrower(nil, id)
}

func (s *UserService) AttachBook(userID, bookID int64) (*model.Book, error) {
	if userID <= 0 || bookID <= 0 {
		return nil, ErrUserInvalidID
	}
	if _, ok := s.repo.GetByID(userID); !ok {
		return nil, ErrUserNotFound
	}
	b, err := s.books.SetBorrower(nil, bookID, userID)
	if err != nil {
		if err == repository.ErrNotFound {
			return nil, ErrBookNotFound
		}
		if err == repository.ErrBookBorrowed {
			return nil, ErrBookAlreadyOwned
		}
		return nil, ErrUserInternal
	}
	return b, nil
}

func (s *UserService) DetachBook(userID, bookID int64) error {
	if userID <= 0 || bookID <= 0 {
		return ErrUserInvalidID
	}
	if _, ok := s.repo.GetByID(userID); !ok {
		return ErrUserNotFound
	}
	_, err := s.books.ClearBorrower(nil, bookID, userID)
	if err != nil {
		if err == repository.ErrNotFound || err == repository.ErrNotBorrowed {
			return ErrRelationNotFound
		}
		return ErrUserInternal
	}
	return nil
}

func normalizeGender(g string) string {
	g = strings.ToLower(strings.TrimSpace(g))
	switch g {
	case "male", "female", "unknown":
		return g
	case "":
		return "unknown"
	}
	return g
}

func validateUser(req model.UserRequest) (string, error) {
	name := strings.TrimSpace(req.Name)
	if name == "" {
		return "", ErrUserNameEmpty
	}
	if len([]rune(name)) > 50 {
		return "", ErrUserNameTooLong
	}
	if req.Age < 0 || req.Age > 150 {
		return "", ErrUserAgeRange
	}
	g := normalizeGender(req.Gender)
	if g != "male" && g != "female" && g != "unknown" {
		return "", ErrUserGenderInvalid
	}
	email := strings.TrimSpace(req.Email)
	if email != "" {
		if len(email) > 100 || !emailRe.MatchString(email) {
			return "", ErrUserEmailFormat
		}
	}
	phone := strings.TrimSpace(req.Phone)
	if phone != "" {
		if len(phone) > 20 || !phoneRe.MatchString(phone) {
			return "", ErrUserPhoneFormat
		}
	}
	status := "active"
	if req.Status != "" {
		status = strings.ToLower(strings.TrimSpace(req.Status))
	}
	if status != "active" && status != "disabled" {
		return "", ErrUserStatusInvalid
	}
	return status, nil
}

var _ = context.Background
