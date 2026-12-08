output "bucket" {
  value = "s3://${aws_s3_bucket.brut.bucket}/raw"
}

output "hote_base" {
  value = var.creer_base ? aws_db_instance.base[0].address : null
}

output "secret_base" {
  value = var.creer_base ? aws_db_instance.base[0].master_user_secret[0].secret_arn : null
}
