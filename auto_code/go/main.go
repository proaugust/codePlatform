package main

import (
	"log"
	"net/http"

	"example.com/autocode/internal/handler"
	"example.com/autocode/internal/repository"
	"example.com/autocode/internal/service"
)

func main() {
	bookRepo := repository.NewBookRepository()
	userRepo := repository.NewUserRepository()

	bookSvc := service.NewBookServiceWithUsers(bookRepo, userRepo)
	userSvc := service.NewUserService(userRepo, bookRepo)

	bookHandler := handler.NewBookHandler(bookSvc)
	userHandler := handler.NewUserHandler(userSvc)

	mux := http.NewServeMux()
	bookHandler.Register(mux)
	userHandler.Register(mux)

	root := handler.Chain(mux, handler.Recover, handler.Logging, handler.CORS)

	addr := "127.0.0.1:8072"
	log.Printf("listening on http://%s", addr)
	if err := http.ListenAndServe(addr, root); err != nil {
		log.Fatal(err)
	}
}
