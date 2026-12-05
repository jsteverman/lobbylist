# LobbyList host: one t4g.micro in the default VPC, Elastic IP, 20GB gp3.
# After apply: deploy/setup.sh on the box, deploy/push_db.sh from the laptop.

terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region = var.region
}

data "aws_ami" "ubuntu_arm" {
  most_recent = true
  owners      = ["099720109477"] # Canonical

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-arm64-server-*"]
  }
  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}

data "aws_vpc" "default" {
  default = true
}

resource "aws_key_pair" "lobbylist" {
  key_name   = "lobbylist"
  public_key = file(var.ssh_public_key_path)
}

resource "aws_security_group" "lobbylist" {
  name        = "lobbylist"
  description = "LobbyList web host"
  vpc_id      = data.aws_vpc.default.id

  ingress {
    description = "ssh"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = [var.ssh_ingress_cidr]
  }
  ingress {
    description = "http (Caddy ACME + redirect)"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  ingress {
    description = "https"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_instance" "lobbylist" {
  ami                    = data.aws_ami.ubuntu_arm.id
  instance_type          = "t4g.micro"
  key_name               = aws_key_pair.lobbylist.key_name
  vpc_security_group_ids = [aws_security_group.lobbylist.id]

  root_block_device {
    volume_type = "gp3"
    volume_size = 20
  }

  metadata_options {
    http_tokens = "required" # IMDSv2 only
  }

  tags = {
    Name = "lobbylist"
  }
}

resource "aws_eip" "lobbylist" {
  domain = "vpc"
  tags = {
    Name = "lobbylist"
  }
}

resource "aws_eip_association" "lobbylist" {
  instance_id   = aws_instance.lobbylist.id
  allocation_id = aws_eip.lobbylist.id
}
