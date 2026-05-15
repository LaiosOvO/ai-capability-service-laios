FROM golang:1.23-alpine AS build

RUN apk add --no-cache git ca-certificates
WORKDIR /src

COPY go.mod go.sum ./
RUN go mod download

COPY cmd ./cmd
COPY internal ./internal

RUN CGO_ENABLED=0 go build -o /bin/server ./cmd/server

FROM alpine:3.20
RUN apk add --no-cache git ca-certificates
COPY --from=build /bin/server /bin/server

WORKDIR /app
EXPOSE 8080

CMD ["/bin/server"]
