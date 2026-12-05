export interface Book {
  id: number
  title: string
  author: string
  isbn: string
  stock: number
  createdAt?: string
  updatedAt?: string
}

export interface CreateBookRequest {
  title: string
  author: string
  isbn: string
  stock: number
}

export interface UpdateStockRequest {
  stock: number
}

export interface HealthResponse {
  status: string
}

export interface User {
  id: number
  name: string
  age: number
  email: string
  phone: string
  status: number
  created_at?: string
  updated_at?: string
}

export interface UserRequest {
  name: string
  age: number
  email: string
  phone: string
  status: number
}
