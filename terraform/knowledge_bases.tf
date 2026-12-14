# ---- Bedrock knowledge bases ----------------------------------------------
# One knowledge base over the case reports and one over the CFR extract. Each
# keeps its vectors in its own index of a shared S3 vector bucket.

locals {
  # Knowledge base name => dataset it reads.
  knowledge_bases = {
    dea6 = "dea6"
    cfr  = "cfr"
  }

  embedding_model_arn = "arn:aws:bedrock:${var.aws_region}::foundation-model/${var.embedding_model_id}"
}

resource "aws_s3vectors_vector_bucket" "kb" {
  vector_bucket_name = "${local.prefix}-kb-vectors-${local.bucket_suffix}"
  force_destroy      = true
}

resource "aws_s3vectors_index" "kb" {
  for_each = local.knowledge_bases

  vector_bucket_name = aws_s3vectors_vector_bucket.kb.vector_bucket_name
  index_name         = each.key
  data_type          = "float32"
  dimension          = var.embedding_dimensions
  distance_metric    = "cosine"

  # Bedrock stores the chunk text and source details as metadata. Marking
  # them non-filterable lifts the small size limit on filterable metadata.
  metadata_configuration {
    non_filterable_metadata_keys = ["AMAZON_BEDROCK_TEXT", "AMAZON_BEDROCK_METADATA"]
  }
}

data "aws_iam_policy_document" "kb_assume" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["bedrock.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [local.account_id]
    }
  }
}

data "aws_iam_policy_document" "kb" {
  statement {
    sid       = "Embed"
    actions   = ["bedrock:InvokeModel"]
    resources = [local.embedding_model_arn]
  }

  statement {
    sid       = "ListSourceBuckets"
    actions   = ["s3:ListBucket"]
    resources = [for kb, dataset in local.knowledge_bases : aws_s3_bucket.demo_data[dataset].arn]
  }

  statement {
    sid       = "ReadSourceFiles"
    actions   = ["s3:GetObject"]
    resources = [for kb, dataset in local.knowledge_bases : "${aws_s3_bucket.demo_data[dataset].arn}/*"]
  }

  statement {
    sid = "UseVectorIndexes"
    actions = [
      "s3vectors:GetIndex",
      "s3vectors:PutVectors",
      "s3vectors:GetVectors",
      "s3vectors:DeleteVectors",
      "s3vectors:QueryVectors",
    ]
    resources = [for index in aws_s3vectors_index.kb : index.index_arn]
  }
}

resource "aws_iam_role" "kb" {
  name               = "${local.prefix}-kb"
  assume_role_policy = data.aws_iam_policy_document.kb_assume.json
}

resource "aws_iam_role_policy" "kb" {
  name   = "knowledge-base"
  role   = aws_iam_role.kb.id
  policy = data.aws_iam_policy_document.kb.json
}

# A new role's permissions take a few seconds to reach Bedrock.
resource "time_sleep" "kb_role" {
  create_duration = "20s"

  depends_on = [aws_iam_role_policy.kb]
}

resource "aws_bedrockagent_knowledge_base" "this" {
  for_each = local.knowledge_bases

  name     = "${local.prefix}-${each.key}"
  role_arn = aws_iam_role.kb.arn

  knowledge_base_configuration {
    type = "VECTOR"

    vector_knowledge_base_configuration {
      embedding_model_arn = local.embedding_model_arn

      embedding_model_configuration {
        bedrock_embedding_model_configuration {
          dimensions          = var.embedding_dimensions
          embedding_data_type = "FLOAT32"
        }
      }
    }
  }

  storage_configuration {
    type = "S3_VECTORS"

    s3_vectors_configuration {
      index_arn = aws_s3vectors_index.kb[each.key].index_arn
    }
  }

  depends_on = [time_sleep.kb_role]
}

resource "aws_bedrockagent_data_source" "this" {
  for_each = local.knowledge_bases

  name              = each.value
  knowledge_base_id = aws_bedrockagent_knowledge_base.this[each.key].id

  # The vectors go when the vector bucket is destroyed, so the data source
  # does not need to clean them up first.
  data_deletion_policy = "RETAIN"

  data_source_configuration {
    type = "S3"

    s3_configuration {
      bucket_arn = aws_s3_bucket.demo_data[each.value].arn
    }
  }
}

# Starts a sync so the knowledge base reads the uploaded files. Runs again
# whenever a file in the dataset changes. Needs the AWS CLI. The sync itself
# takes a minute or two after "terraform apply" returns.
resource "terraform_data" "kb_sync" {
  for_each = local.knowledge_bases

  triggers_replace = {
    data_source = aws_bedrockagent_data_source.this[each.key].data_source_id
    files = sha1(join(",", [
      for key, object in aws_s3_object.demo_data :
      "${key}:${object.source_hash}" if startswith(key, "${each.value}/")
    ]))
  }

  provisioner "local-exec" {
    command = "aws bedrock-agent start-ingestion-job --knowledge-base-id ${aws_bedrockagent_knowledge_base.this[each.key].id} --data-source-id ${aws_bedrockagent_data_source.this[each.key].data_source_id} --region ${var.aws_region}"
  }
}
