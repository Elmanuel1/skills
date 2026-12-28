# Uploading product catalogs (notes gathered for the article)

From the engineering wiki (wiki/domain.md): "Accepted types: PDF, PNG, JPEG, ZIP (ZIPs are expanded into child
rows). Max upload size: 100 MB."

From the web app (lib/products/catalog-upload-rules.ts, current main):
  export const MAX_FILE_SIZE = 500 * 1024 * 1024;   // 500 MB
  export const MAX_FILES = 10;
  only .pdf files are accepted; a file that can't go is left out with a reason: "not a PDF", "over 500 MB",
  "empty file", "name over 200 characters"

From the API spec (FileUploadRequest.file_size maximum 524288000, that is 500 MB).

The screen: on a new product list, "How do you want to start?" offers "Import product catalogs" ("Upload the PDFs and
let us pull out the products and categories.") and "Enter details by hand".
An import is what customers call one run over a shop's catalogs.
Engineers call an import an "ingestion".
Support email: support@example.com
