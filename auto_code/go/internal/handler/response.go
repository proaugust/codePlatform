package handler

import (
	"encoding/json"
	"errors"
	"log"
	"net/http"
	"strconv"

	"example.com/autocode/internal/service"
)

type Response struct {
	Code    int    `json:"code"`
	Message string `json:"message"`
	Error   string `json:"error,omitempty"`
	Data    any    `json:"data,omitempty"`
}

type apiResponse = Response

func writeJSON(w http.ResponseWriter, status int, v interface{}) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(status)
	if v != nil {
		_ = json.NewEncoder(w).Encode(v)
	}
}

func writeSuccess(w http.ResponseWriter, status int, message string, data any) {
	writeJSON(w, status, Response{Code: 0, Message: message, Data: data})
}

func writeError(w http.ResponseWriter, err error) {
	writeServiceError(w, err)
}

func writeInternalError(w http.ResponseWriter) {
	writeJSON(w, http.StatusInternalServerError, Response{
		Code:    http.StatusInternalServerError,
		Message: "internal server error",
		Error:   "internal_error",
	})
}

func writeServiceError(w http.ResponseWriter, err error) {
	var ae *service.ApiError
	if !errors.As(err, &ae) {
		log.Printf("internal error: %v", err)
		writeInternalError(w)
		return
	}
	log.Printf("api error status=%d code=%s msg=%s", ae.Status, ae.Code, ae.Message)
	writeJSON(w, ae.Status, Response{Code: ae.Status, Message: ae.Message, Error: ae.Code})
}

func parseID(r *http.Request) (int64, error) {
	raw := r.PathValue("id")
	id, err := strconv.ParseInt(raw, 10, 64)
	if err != nil || id <= 0 {
		return 0, service.ErrInvalidID
	}
	return id, nil
}

func decodeBody(r *http.Request, v interface{}) error {
	dec := json.NewDecoder(r.Body)
	if err := dec.Decode(v); err != nil {
		log.Printf("decodeBody %s %s failed: %v", r.Method, r.URL.Path, err)
		return service.ErrValidation
	}
	return nil
}
