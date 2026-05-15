package main

import (
	"log"
	"os"

	"ai-capability-service/internal/api"
	"ai-capability-service/internal/core"
)

func main() {
	_ = core.GetConfig() // 触发 .env 加载

	port := os.Getenv("GO_PORT")
	if port == "" {
		port = "8080"
	}
	r := api.SetupRouter()
	addr := "0.0.0.0:" + port
	log.Printf("AI capability service (Go) listening on %s", addr)
	if err := r.Run(addr); err != nil {
		log.Fatal(err)
	}
}
