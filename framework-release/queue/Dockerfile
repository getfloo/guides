FROM composer:2@sha256:ca11f643d7791ebdd90a34fc20caf11380d434007ae539a9ea75cd9212e13dca AS composer
FROM php:8.4-cli-alpine@sha256:c9d55046ede7de592a7af08e95bad3d634c9872042ecc4dfc6c86309dc7a3f0e
RUN apk add --no-cache libpq unzip \
 && apk add --no-cache --virtual .build-deps libpq-dev \
 && docker-php-ext-install -j2 pdo_pgsql pcntl \
 && apk del .build-deps
COPY --from=composer /usr/bin/composer /usr/local/bin/composer
WORKDIR /proof
RUN composer create-project --no-install --no-scripts --no-plugins --prefer-dist --no-interaction laravel/laravel . 13.11.0
COPY inputs/composer.json inputs/composer.lock ./
RUN composer install --no-scripts --no-plugins --prefer-dist --no-dev --no-interaction --no-progress \
 && composer check-platform-reqs --no-dev
COPY inputs/Receipt.php inputs/EncryptedReceipt.php ./app/Jobs/
COPY inputs/check.sh inputs/probe.php ./
CMD ["sh", "check.sh"]
