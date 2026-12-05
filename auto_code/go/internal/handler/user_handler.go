package handler

import (
	"net/http"
	"strconv"

	"example.com/autocode/internal/model"
	"example.com/autocode/internal/service"
)

type UserHandler struct {
	svc *service.UserService
}

func NewUserHandler(svc *service.UserService) *UserHandler {
	return &UserHandler{svc: svc}
}

func (h *UserHandler) Register(mux *http.ServeMux) {
	mux.HandleFunc("GET /api/users", h.list)
	mux.HandleFunc("POST /api/users", h.create)
	mux.HandleFunc("GET /api/users/{id}", h.get)
	mux.HandleFunc("PUT /api/users/{id}", h.update)
	mux.HandleFunc("DELETE /api/users/{id}", h.delete)
	mux.HandleFunc("GET /api/users/{id}/books", h.listBooks)
	mux.HandleFunc("POST /api/users/{id}/books", h.attachBook)
	mux.HandleFunc("DELETE /api/users/{id}/books/{bookId}", h.detachBook)
}

func parseUserID(r *http.Request) (int64, error) {
	id, err := strconv.ParseInt(r.PathValue("id"), 10, 64)
	if err != nil || id <= 0 {
		return 0, service.ErrUserInvalidID
	}
	return id, nil
}

func parseBookID(r *http.Request) (int64, error) {
	id, err := strconv.ParseInt(r.PathValue("bookId"), 10, 64)
	if err != nil || id <= 0 {
		return 0, service.ErrInvalidID
	}
	return id, nil
}

func (h *UserHandler) list(w http.ResponseWriter, r *http.Request) {
	keyword := r.URL.Query().Get("keyword")
	if keyword == "" {
		keyword = r.URL.Query().Get("name")
	}
	status := r.URL.Query().Get("status")
	users := h.svc.List(keyword, status)
	writeSuccess(w, http.StatusOK, "ok", users)
}

func (h *UserHandler) get(w http.ResponseWriter, r *http.Request) {
	id, err := parseUserID(r)
	if err != nil {
		writeServiceError(w, err)
		return
	}
	u, err := h.svc.Get(id)
	if err != nil {
		writeServiceError(w, err)
		return
	}
	writeSuccess(w, http.StatusOK, "ok", u)
}

func (h *UserHandler) create(w http.ResponseWriter, r *http.Request) {
	var req model.UserRequest
	if err := decodeBody(r, &req); err != nil {
		writeServiceError(w, err)
		return
	}
	u, err := h.svc.Create(req)
	if err != nil {
		writeServiceError(w, err)
		return
	}
	writeSuccess(w, http.StatusCreated, "ok", u)
}

func (h *UserHandler) update(w http.ResponseWriter, r *http.Request) {
	id, err := parseUserID(r)
	if err != nil {
		writeServiceError(w, err)
		return
	}
	var req model.UserRequest
	if err := decodeBody(r, &req); err != nil {
		writeServiceError(w, err)
		return
	}
	u, err := h.svc.Update(id, req)
	if err != nil {
		writeServiceError(w, err)
		return
	}
	writeSuccess(w, http.StatusOK, "ok", u)
}

func (h *UserHandler) delete(w http.ResponseWriter, r *http.Request) {
	id, err := parseUserID(r)
	if err != nil {
		writeServiceError(w, err)
		return
	}
	if err := h.svc.Delete(id); err != nil {
		writeServiceError(w, err)
		return
	}
	writeSuccess(w, http.StatusOK, "ok", nil)
}

func (h *UserHandler) listBooks(w http.ResponseWriter, r *http.Request) {
	id, err := parseUserID(r)
	if err != nil {
		writeServiceError(w, err)
		return
	}
	books, err := h.svc.ListBooks(id)
	if err != nil {
		writeServiceError(w, err)
		return
	}
	writeSuccess(w, http.StatusOK, "ok", books)
}

func (h *UserHandler) attachBook(w http.ResponseWriter, r *http.Request) {
	id, err := parseUserID(r)
	if err != nil {
		writeServiceError(w, err)
		return
	}
	var req model.LinkBookRequest
	if err := decodeBody(r, &req); err != nil {
		writeServiceError(w, err)
		return
	}
	rec, err := h.svc.AttachBook(id, req.BookID)
	if err != nil {
		writeServiceError(w, err)
		return
	}
	writeSuccess(w, http.StatusCreated, "ok", rec)
}

func (h *UserHandler) detachBook(w http.ResponseWriter, r *http.Request) {
	id, err := parseUserID(r)
	if err != nil {
		writeServiceError(w, err)
		return
	}
	bookID, err := parseBookID(r)
	if err != nil {
		writeServiceError(w, err)
		return
	}
	if err := h.svc.DetachBook(id, bookID); err != nil {
		writeServiceError(w, err)
		return
	}
	writeSuccess(w, http.StatusOK, "ok", nil)
}
