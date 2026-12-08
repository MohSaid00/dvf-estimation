terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.region
  default_tags {
    tags = { projet = "dvf-estimation" }
  }
}

data "aws_caller_identity" "moi" {}

# Alerte de dépense : créée même sans base de données.
# Les crédits sont exclus du calcul, pour voir la consommation réelle.
resource "aws_budgets_budget" "mensuel" {
  name         = "dvf-estimation"
  budget_type  = "COST"
  limit_amount = "5"
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  cost_types {
    include_credit = false
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 50
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.email_alerte]
  }
}

# Zone brute
resource "aws_s3_bucket" "brut" {
  bucket        = "dvf-brut-${data.aws_caller_identity.moi.account_id}"
  force_destroy = true # données publiques, retéléchargeables
}

resource "aws_s3_bucket_public_access_block" "brut" {
  bucket                  = aws_s3_bucket.brut.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# Droits minimaux du pipeline : à attacher à l'utilisateur ou au rôle qui l'exécute
resource "aws_iam_policy" "pipeline" {
  name = "dvf-pipeline"
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["s3:ListBucket"]
        Resource = aws_s3_bucket.brut.arn
      },
      {
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:PutObject"]
        Resource = "${aws_s3_bucket.brut.arn}/*"
      }
    ]
  })
}

# Base managée, désactivée par défaut (c'est elle qui consomme les crédits)
data "aws_vpc" "defaut" {
  default = true
}

resource "aws_security_group" "base" {
  count  = var.creer_base ? 1 : 0
  name   = "dvf-base"
  vpc_id = data.aws_vpc.defaut.id

  ingress {
    from_port   = 5432
    to_port     = 5432
    protocol    = "tcp"
    cidr_blocks = ["${var.mon_ip}/32"] # uniquement ton adresse
  }
}

resource "aws_db_instance" "base" {
  count                       = var.creer_base ? 1 : 0
  identifier                  = "dvf"
  engine                      = "postgres"
  engine_version              = "16"
  instance_class              = "db.t4g.micro"
  allocated_storage           = 20
  storage_encrypted           = true
  db_name                     = "dvf"
  username                    = "dvf"
  manage_master_user_password = true # mot de passe dans Secrets Manager, pas dans le code
  publicly_accessible         = true
  vpc_security_group_ids      = [aws_security_group.base[0].id]
  backup_retention_period     = 0
  skip_final_snapshot         = true
}
