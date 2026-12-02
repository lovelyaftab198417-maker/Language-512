# Frontend

This project was generated using [Angular CLI](https://github.com/angular/angular-cli) version 22.3.0.

## Development server

To start a local development server, run:

```bash
ng serve
```

Once the server is running, open your browser and navigate to `http://localhost:4200/`. The application will automatically reload whenever you modify any of the source files.

## npm scripts

Run these commands from the `frontend` directory:

- `npm start` or `npm run dev`: start the development server.
- `npm run build` or `npm run build:dev`: build for production or development.
- `npm run watch`: rebuild development output when files change.
- `npm test` or `npm run test:ci`: run unit tests interactively or once.
- `npm run typecheck`: check application and test TypeScript.
- `npm run format` or `npm run format:check`: format source files or check their formatting with Prettier.
- `npm run serve:ssr:frontend`: serve an existing production build.

Autoprefixer runs automatically on CSS during Angular builds, using Browserslist targets.

## Voice Lab

Voice Lab provides browser speech recognition and text-to-speech, without voice cloning. Microphone recognition requires browser support and permission; availability and processing depend on the browser. The transcript can be sent to the translation form. Voice selection, speed, and pitch depend on the browser's speech synthesis support.

## Code scaffolding

Angular CLI includes powerful code scaffolding tools. To generate a new component, run:

```bash
ng generate component component-name
```

For a complete list of available schematics (such as `components`, `directives`, or `pipes`), run:

```bash
ng generate --help
```

## Building

To build the project run:

```bash
ng build
```

This will compile your project and store the build artifacts in the `dist/` directory. By default, the production build optimizes your application for performance and speed.

## Running unit tests

To execute unit tests with the [Vitest](https://vitest.dev/) test runner, use the following command:

```bash
ng test
```

## Running end-to-end tests

For end-to-end (e2e) testing, run:

```bash
ng e2e
```

Angular CLI does not come with an end-to-end testing framework by default. You can choose one that suits your needs.

## Additional Resources

For more information on using the Angular CLI, including detailed command references, visit the [Angular CLI Overview and Command Reference](https://angular.dev/tools/cli) page.
