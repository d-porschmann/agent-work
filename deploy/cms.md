# Deploy notes: cms

Deploy knowledge for cms only. Shared knowledge lives in
`deploy/platform.md`.

Status per entry: `[verified YYYY-MM-DD: <source>]` or `[hypothesis]`.

## nginx

- The nginx image does not use `docker/nginx/fastcgi.conf`. The Dockerfile
  never copies it to `/etc/nginx/conf.d/` (unlike oea), and it removes
  `/var/www/drupal/docker` after `COPY .`. nginx runs with the default
  config of the base image, so a change to `fastcgi.conf` has no effect on
  any environment. The file is also outdated (paths like
  `/centraal-beheer-cms/`, untouched since 2022 apart from one line).
  Copying it into the image as is could break the site.
  [verified 2026-12-01: docker/nginx/Dockerfile on tag 2.1.6, live 200 on
  /core/install.php despite the block in fastcgi.conf] [team candidate]

## Open questions

- What does the default nginx config of the base image `nginx-hardened`
  answer for a PHP file that does not exist? Check `/core/install.php` on
  cms after the DRUPAL-5059 deploy.
