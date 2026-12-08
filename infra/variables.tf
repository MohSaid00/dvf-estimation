variable "region" {
  type    = string
  default = "eu-west-3"
}

variable "email_alerte" {
  type        = string
  description = "Adresse qui reçoit l'alerte de budget"
}

variable "creer_base" {
  type    = bool
  default = false
}

variable "mon_ip" {
  type        = string
  default     = "127.0.0.1"
  description = "Ton adresse IPv4 publique, sans /32"
}
