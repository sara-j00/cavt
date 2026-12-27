import {defineConfig} from 'vite';
export default defineConfig({server:{host:'127.0.0.1',proxy:{
  '^/(api|auth|admin|documents|document-reviews|file-access|health)(/|$)':'http://127.0.0.1:8000'
}}});
