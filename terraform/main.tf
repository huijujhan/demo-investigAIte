# The backend for InvestigAIte: demo data in S3, an Athena table, two Bedrock
# knowledge bases and the Lambda functions the app calls. The Streamlit app
# itself runs on the developer's machine. "terraform destroy" removes all of
# it; the files under ../data and ../lambda are the source and are not touched.

data "aws_caller_identity" "current" {}

locals {
  account_id = data.aws_caller_identity.current.account_id
  prefix     = "${var.project_name}-${var.environment}"

  # Bucket names must be unique across all of AWS, so they end with the
  # account ID.
  bucket_suffix = local.account_id
}

# ---- Demo data ------------------------------------------------------------
# One bucket per dataset under ../data, filled with the files in that folder.

locals {
  # Dataset name => folder under ../data.
  demo_datasets = {
    arcos = "arcos"
    cfr   = "cfr"
    dea6  = "dea6-reports"
  }

  demo_data_dir = "${path.module}/../data"

  # Every file in every dataset folder, keyed "dataset/path". Dotfiles are
  # skipped.
  demo_files = merge([
    for name, dir in local.demo_datasets : {
      for file in fileset("${local.demo_data_dir}/${dir}", "**") :
      "${name}/${file}" => {
        dataset = name
        key     = file
        source  = "${local.demo_data_dir}/${dir}/${file}"
      }
      if !startswith(basename(file), ".")
    }
  ]...)

  demo_content_types = {
    csv = "text/csv"
    pdf = "application/pdf"
    txt = "text/plain"
  }
}

resource "aws_s3_bucket" "demo_data" {
  for_each = local.demo_datasets

  bucket = "${local.prefix}-${each.key}-${local.bucket_suffix}"

  # Lets "terraform destroy" remove the bucket with its files. The files are
  # copies of what is in ../data, so nothing is lost.
  force_destroy = true
}

resource "aws_s3_bucket_public_access_block" "demo_data" {
  for_each = aws_s3_bucket.demo_data

  bucket = each.value.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_object" "demo_data" {
  for_each = local.demo_files

  bucket = aws_s3_bucket.demo_data[each.value.dataset].id
  key    = each.value.key
  source = each.value.source

  # Re-uploads a file when its content changes.
  source_hash = filemd5(each.value.source)

  # Files with no extension (the case reports) are plain text.
  content_type = lookup(
    local.demo_content_types,
    lower(element(reverse(split(".", basename(each.value.key))), 0)),
    "text/plain"
  )
}
