package service

import (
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
	repo *repository.UserRepository
}

func NewUserService(repo *repository.UserRepository) *UserService {
	return &UserService{repo: repo}
}

func (s *UserService) List() []*model.User {
	return s.repo.List()
}

func (s *UserService) Get(id int64) (*model.User, error) {
	if id <= 0 {
		return nil, ErrUserInvalidID
	}
	u, ok := s.repo.GetByID(id)
	if !ok {
		return nil, ErrUserNotFound
	}
	return u, nil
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
	if !s.repo.Delete(id) {
		return ErrUserNotFound
	}
	return nil
}

func validateUser(req model.UserRequest) (int, error) {
	name := strings.TrimSpace(req.Name)
	if name == "" {
		return 0, ErrUserNameEmpty
	}
	if len([]rune(name)) > 50 {
		return 0, ErrUserNameTooLong
	}
	if req.Age < 0 || req.Age > 150 {
		return 0, ErrUserAgeRange
	}
	email := strings.TrimSpace(req.Email)
	if email != "" {
		if len(email) > 100 || !emailRe.MatchString(email) {
			return 0, ErrUserEmailFormat
		}
	}
	phone := strings.TrimSpace(req.Phone)
	if phone != "" {
		if len(phone) > 20 || !phoneRe.MatchString(phone) {
			return 0, ErrUserPhoneFormat
		}
	}
	status := 1
	if req.Status != nil {
		status = *req.Status
	}
	if status != 0 && status != 1 {
		return 0, ErrUserStatusInvalid
	}
	return status, nil
}
