import { PGlite } from '@electric-sql/pglite'
import { PGLiteSocketServer } from '@electric-sql/pglite-socket'

const [, , dataDir, rawPort] = process.argv
const port = Number(rawPort)
const db = await PGlite.create(dataDir)
const socket = new PGLiteSocketServer({db, host: '127.0.0.1', port, maxConnections: 1})
await socket.start()
console.log('Local PostgreSQL runtime is ready.')
let closing = false
async function stop() {
  if (closing) return
  closing = true
  try {
    await socket.stop()
    await db.close()
  } finally {
    process.exit()
  }
}
process.on('SIGINT', stop)
process.on('SIGTERM', stop)
