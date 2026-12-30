# Build context
Place .dockerignore beside the Dockerfile. Exclude .env files, private keys, local caches, .git and node_modules from the build context. Keep dependency manifests and lockfiles available for reproducible builds. Never pass credentials in build arguments.
