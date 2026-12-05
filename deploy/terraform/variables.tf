variable "region" {
  description = "AWS region"
  type        = string
  default     = "us-east-1"
}

variable "ssh_public_key_path" {
  description = "Path to the SSH public key for the instance"
  type        = string
  default     = "~/.ssh/id_ed25519.pub"
}

variable "ssh_ingress_cidr" {
  description = "CIDR allowed to ssh; tighten to <your-ip>/32"
  type        = string
  default     = "0.0.0.0/0"
}
