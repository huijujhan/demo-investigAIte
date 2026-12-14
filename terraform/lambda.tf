# ---- Lambda functions -----------------------------------------------------
# Packaged from ../lambda/<folder>. The app calls the ARCOS and DEA-6
# functions by name; the CFR function is kept for reference.

locals {
  lambdas = {
    arcos = {
      name   = var.arcos_lambda_name
      folder = "arcos-nl-sql-handler"
      environment = {
        MODEL_ID        = var.model_id
        ATHENA_DATABASE = aws_glue_catalog_database.arcos.name
        ATHENA_OUTPUT   = "s3://${aws_s3_bucket.athena_results.bucket}/results/"
      }
    }
    dea6 = {
      name   = var.dea6_lambda_name
      folder = "dea6-bedrock-kb-handler"
      environment = {
        MODEL_ID = var.model_id
        KB_ID    = aws_bedrockagent_knowledge_base.this["dea6"].id
      }
    }
    cfr = {
      name   = var.cfr_lambda_name
      folder = "cfr-bedrock-kb-handler"
      environment = {
        MODEL_ID = var.model_id
        KB_ID    = aws_bedrockagent_knowledge_base.this["cfr"].id
      }
    }
  }

  # The model ID may be an inference profile that routes to several regions.
  model_arns = [
    "arn:aws:bedrock:*::foundation-model/*",
    "arn:aws:bedrock:*:${local.account_id}:inference-profile/*",
  ]
}

data "archive_file" "lambda" {
  for_each = local.lambdas

  type        = "zip"
  source_dir  = "${path.module}/../lambda/${each.value.folder}"
  output_path = "${path.module}/.build/${each.value.folder}.zip"
  excludes    = ["__pycache__"]
}

data "aws_iam_policy_document" "lambda_assume" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "lambda" {
  for_each = local.lambdas

  name               = "${local.prefix}-${each.key}-lambda"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

resource "aws_cloudwatch_log_group" "lambda" {
  for_each = local.lambdas

  name              = "/aws/lambda/${each.value.name}"
  retention_in_days = 14
}

data "aws_iam_policy_document" "lambda" {
  for_each = local.lambdas

  statement {
    sid       = "WriteLogs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.lambda[each.key].arn}:*"]
  }

  statement {
    sid       = "InvokeModel"
    actions   = ["bedrock:InvokeModel"]
    resources = local.model_arns
  }

  # Knowledge base functions search their own knowledge base.
  dynamic "statement" {
    for_each = contains(keys(local.knowledge_bases), each.key) ? [1] : []

    content {
      sid       = "SearchKnowledgeBase"
      actions   = ["bedrock:Retrieve"]
      resources = [aws_bedrockagent_knowledge_base.this[each.key].arn]
    }
  }

  # The ARCOS function runs Athena queries over the ARCOS table.
  dynamic "statement" {
    for_each = each.key == "arcos" ? [1] : []

    content {
      sid = "RunQueries"
      actions = [
        "athena:StartQueryExecution",
        "athena:GetQueryExecution",
        "athena:GetQueryResults",
      ]
      resources = ["arn:aws:athena:${var.aws_region}:${local.account_id}:workgroup/primary"]
    }
  }

  dynamic "statement" {
    for_each = each.key == "arcos" ? [1] : []

    content {
      sid     = "ReadTableDefinition"
      actions = ["glue:GetDatabase", "glue:GetTable", "glue:GetPartitions"]
      resources = [
        "arn:aws:glue:${var.aws_region}:${local.account_id}:catalog",
        aws_glue_catalog_database.arcos.arn,
        aws_glue_catalog_table.arcos.arn,
      ]
    }
  }

  dynamic "statement" {
    for_each = each.key == "arcos" ? [1] : []

    content {
      sid       = "ReadArcosData"
      actions   = ["s3:GetObject", "s3:ListBucket", "s3:GetBucketLocation"]
      resources = [aws_s3_bucket.demo_data["arcos"].arn, "${aws_s3_bucket.demo_data["arcos"].arn}/*"]
    }
  }

  dynamic "statement" {
    for_each = each.key == "arcos" ? [1] : []

    content {
      sid = "WriteQueryResults"
      actions = [
        "s3:GetObject",
        "s3:PutObject",
        "s3:ListBucket",
        "s3:GetBucketLocation",
        "s3:AbortMultipartUpload",
      ]
      resources = [aws_s3_bucket.athena_results.arn, "${aws_s3_bucket.athena_results.arn}/*"]
    }
  }
}

resource "aws_iam_role_policy" "lambda" {
  for_each = local.lambdas

  name   = "function"
  role   = aws_iam_role.lambda[each.key].id
  policy = data.aws_iam_policy_document.lambda[each.key].json
}

resource "aws_lambda_function" "this" {
  for_each = local.lambdas

  function_name = each.value.name
  role          = aws_iam_role.lambda[each.key].arn
  runtime       = var.lambda_runtime
  handler       = "lambda_function.lambda_handler"
  timeout       = 90
  memory_size   = 256

  filename         = data.archive_file.lambda[each.key].output_path
  source_code_hash = data.archive_file.lambda[each.key].output_base64sha256

  environment {
    variables = each.value.environment
  }

  depends_on = [aws_iam_role_policy.lambda, aws_cloudwatch_log_group.lambda]
}
