# Spike: build a kit with Docker Bake (question 5).
target "gcp-auth" {
  context    = "kits/gcp-auth"
  dockerfile = "gcp-auth.yaml"
  output     = ["type=oci,dest=out/gcp-auth,tar=false"]
}
