output "public_ip" {
  description = "Elastic IP — point DNS here"
  value       = aws_eip.lobbylist.public_ip
}

output "ssh" {
  value = "ssh ubuntu@${aws_eip.lobbylist.public_ip}"
}

output "ami" {
  description = "Resolved Ubuntu 24.04 arm64 AMI"
  value       = data.aws_ami.ubuntu_arm.id
}
