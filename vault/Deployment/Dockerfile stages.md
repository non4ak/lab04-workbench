# Dockerfile stages
Use two stages for deployment. Give the builder a name and copy only runtime artifacts into the final image. Pin numeric image tags in every FROM instruction. Prefer the same Linux distribution for compiled dependencies in both stages. Use an exec-form CMD and verify the startup path.
