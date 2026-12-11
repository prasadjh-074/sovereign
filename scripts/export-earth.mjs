import {createRequire} from 'node:module'
import {readFileSync,writeFileSync} from 'node:fs'
const web = createRequire(new URL('../web/package.json',import.meta.url))
const {feature} = web('topojson-client')
const source = JSON.parse(readFileSync(web.resolve('world-atlas/countries-110m.json'),'utf8'))
const collection = feature(source, source.objects.countries)
collection.features = collection.features.filter(item=>item.properties.name!=='Antarctica')
writeFileSync(new URL('../web/public/earth.geojson',import.meta.url), JSON.stringify(collection))
