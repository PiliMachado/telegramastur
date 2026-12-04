import { catalogActivities } from "../../NEXAR2.0/src/catalog.ts"
import { activityDetails } from "../../NEXAR2.0/src/activityDetails.ts"
import { frequentlyAskedQuestions } from "../../NEXAR2.0/src/data/howItWorks.ts"
import { writeFileSync } from "node:fs"
const desc = new Map(activityDetails.map(d => [d.activity.name, d.description]))
const out = catalogActivities.map(a => ({
  id: a.id, nombre: a.name, categoria: a.category, lugar: a.place, horario: a.schedule,
  costo: a.cost, institucion: a.institution.replace(" · Verificada", ""), verificada: a.institution.includes("Verificada"),
  descripcion: desc.get(a.name) ?? ""
}))
writeFileSync(new URL("../data/actividades.json", import.meta.url), JSON.stringify(out, null, 2) + "\n")
writeFileSync(new URL("../data/preguntas.json", import.meta.url), JSON.stringify(frequentlyAskedQuestions.map(f=>({pregunta:f.question, respuesta:f.answer})), null, 2) + "\n")
console.log(out.length, out.filter(o=>o.descripcion).length)
console.log([...new Set(out.map(o=>o.categoria))], [...new Set(out.map(o=>o.institucion))], [...new Set(out.map(o=>o.costo))])
