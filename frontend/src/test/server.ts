/** Mock API (MSW): each test adds the handlers it needs with ``server.use(...)``. */
import { setupServer } from "msw/node";

export const server = setupServer();
