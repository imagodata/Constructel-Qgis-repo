FROM nginx:1.27-alpine

# git: git-http-backend for smart HTTP clone/pull (lecture seule : push ferme le 21/12/2026)
# fcgiwrap: CGI wrapper so nginx can proxy to git-http-backend
# python3: historiquement pour le hook post-receive (plus de push HTTP depuis le 21/12/2026)
# bash: required by scripts and post-receive hook
RUN apk add --no-cache git git-daemon fcgiwrap python3 bash

# Nginx vhost + container entrypoint
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY docker/entrypoint.sh /entrypoint.sh

# Run as non-root user for security. uid 1001 matches host owner of the
# bind-mounted resource-repo* directories (montes en lecture seule).
RUN addgroup -g 1001 -S appgroup && \
    adduser -u 1001 -S appuser -G appgroup && \
    chown -R appuser:appgroup /var/cache/nginx /var/log/nginx /etc/nginx/conf.d && \
    touch /var/run/nginx.pid && chown appuser:appgroup /var/run/nginx.pid && \
    chmod +x /entrypoint.sh

USER appuser

WORKDIR /usr/share/nginx/html

ENTRYPOINT ["/entrypoint.sh"]
