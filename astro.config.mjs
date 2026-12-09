// @ts-check
import { defineConfig } from 'astro/config';

export default defineConfig({
  site: 'https://ltkien0105.github.io',
  base: '/peanuts-compat',
  output: 'static',
  trailingSlash: 'always',
  i18n: {
    locales: ['en', 'vi'],
    defaultLocale: 'en',
    routing: { prefixDefaultLocale: false },
  },
});
