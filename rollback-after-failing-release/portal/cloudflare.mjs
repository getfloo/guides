import { portal, snapshot } from "./portal.mjs";
export default {
  fetch(req, env) {
    return portal(req, env.DB.connectionString, BUILD_REVISION);
  },
  async scheduled(controller, env) {
    const day = new Date(controller.scheduledTime).toISOString().slice(0, 10);
    await snapshot(env.DB.connectionString, day, BUILD_REVISION);
  },
};
