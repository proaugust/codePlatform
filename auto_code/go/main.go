package main

import (
	"context"
	"log"
	"net/http"
	"os"

	"example.com/autocode/internal/handler"
	"example.com/autocode/internal/repository"
	"example.com/autocode/internal/service"
)

func main() {
	ctx := context.Background()
	repo, err := repository.NewBookRepository(ctx, os.Getenv("DATABASE_URL"))
	if err != nil {
		log.Fatalf("connect database: %v", err)
	}
	defer repo.Close()

	svc := service.NewBookService(repo)
	bookHandler := handler.NewBookHandler(svc)

	userRepo := repository.NewUserRepository()
	userSvc := service.NewUserService(userRepo)
	userHandler := handler.NewUserHandler(userSvc)

	mux := http.NewServeMux()
	bookHandler.Register(mux)
	userHandler.Register(mux)

	mux.Handle("GET /health", http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json; charset=utf-8")
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte(`{"status":"ok"}`))
	}))

	mux.Handle("/", http.FileServer(http.Dir("web")))

	root := handler.Chain(mux, handler.Recover, handler.Logging, handler.CORS)

	addr := "127.0.0.1:8072"
	log.Printf("listening on http://%s", addr)
	if err := http.ListenAndServe(addr, root); err != nil {
		log.Fatal(err)
	}
}
