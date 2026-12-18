## Coding Practices 

##### General 
1. Functions should try to be under 50 lines of code and never more than 100 lines.
2. Function names should be verbs.
3. Do not complicate code unnecessarily and keep cognitive complexity low. Keep it simple and readable.
4. Document nontrivial functions.
5. Don't overengineer solutions to answer what-if's that are impractical given the scope of the project.
6. Avoid circular dependencies between modules, not just at the code level, but at the concept level as well.
7. Designs should follow a top-down approach.
8. Designs should follow a declarative approach. Prefer config-driven solutions by identifying the immutable inputs to the program.
9. A given file size should PREFERABLY stay under 500 lines of code; that said, this should not be forced if it makes no sense.
10. If there are third party libraries that get the job done, use them; don't reinvent the wheel.
11. Organize related functions or classes together in packages.
12. Avoid polling calls in favor of event-driven or callback-based approaches.
13. Respect encapsulation and avoid global variables.
14. Prefer composition to inheritance.
15. Use concrete data classes if fields are known over nested lists and maps.

#### Python
1. Follow the [PEP 8](https://www.python.org/dev/peps/pep-0008/) style guide for Python code.
2. Functions should all use type hints for input parameters and returns.
3. Functions with strictly more than two parameters should take named arguments.
4. Use polymorphism to abstract implementations, specifically vendor level details outside their own packages.
5. Group related functions together in classes and utilize private methods (underscored prefix) to encapsulate implementation details.
6. Identify cross-cutting concerns and abstract them into separate modules or classes, or hide them behind decorators.
7. A package should be based on a high level concept, and show group together lower level subconcepts.
8. Module files should also represent a concept.
9. Group static constants used by different modules into their own module (e.g. consts.py)

#### TypeScript
1. Code lives in `web/` and is checked by `npm run verify` (type-check, lint, build); it must pass with no warnings. The rules a tool can hold are in `web/tsconfig.json` and `web/eslint.config.ts`.
2. TypeScript is `strict`: every function declares its parameter and return types, and `any` is not used. Use `unknown` and narrow it.
3. Functions with strictly more than two parameters should take a single options object instead.
4. Use the generated API client (`web/client/`, imported as `$client`) and its types as they are; never hand-write a request or redeclare a shape the API already defines.
5. Group related state and behaviour in classes, with `#private` members for implementation details. State shared by components lives in a `.svelte.ts` class whose fields are runes (`$state`, `$derived`), never in module-level variables.
6. Components (`.svelte`) only lay out and bind; computation goes in plain functions in a `.ts` module next to them, so it can be read and tested on its own.
7. A folder under `web/src/` is a concept (a section of the app, the shell, `lib/`); a section never imports from another section, only from `lib/`.
8. The page's own records go in `lib/models.ts` as `interface`s, and constants shared by modules in `lib/consts.ts`.
9. Styles belong to their component (`<style>`, scoped by Svelte); only the theme's tokens and the classes every section shares go in `src/app.css`. Nothing animates forever.
