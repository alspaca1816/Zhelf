'use strict';
function node(tag, text, className) { const item = document.createElement(tag); if (text !== undefined) item.textContent = text; if (className) item.className = className; return item; }
function contractType(schema) {
  if (schema.$ref) return schema.$ref.split('/').pop();
  if (schema.enum) return schema.enum.map(value => JSON.stringify(value)).join(' | ');
  if (schema.anyOf) return schema.anyOf.map(contractType).join(' | ');
  if (schema.type === 'array') return `array<${contractType(schema.items)}>`;
  return `${schema.type || 'object'}${schema.format ? ` (${schema.format})` : ''}`;
}
async function reference() {
  const response = await fetch('/openapi.json'); if (!response.ok) throw new Error('Cannot load OpenAPI schema.'); const schema = await response.json();
  const reference = document.querySelector('#api-reference'); reference.replaceChildren();
  for (const [path, methods] of Object.entries(schema.paths)) for (const [method, operation] of Object.entries(methods)) {
    const section = node('section', undefined, 'entry-card'); section.append(node('p', `${method.toUpperCase()} ${path}`, 'eyebrow'), node('h2', operation.summary));
    if (operation.description) section.append(node('p', operation.description));
    for (const parameter of operation.parameters || []) section.append(node('p', `${parameter.name} (${parameter.in}${parameter.required ? ', required' : ', optional'}): ${contractType(parameter.schema)}${parameter.schema.default !== undefined ? `; default ${JSON.stringify(parameter.schema.default)}` : ''}${parameter.schema.minimum !== undefined ? `; min ${parameter.schema.minimum}` : ''}${parameter.schema.maximum !== undefined ? `; max ${parameter.schema.maximum}` : ''}`, 'small'));
    if (operation.requestBody) section.append(node('p', `JSON body: ${contractType(operation.requestBody.content['application/json'].schema)}`));
    section.append(node('p', `Responses: ${Object.entries(operation.responses).map(([code, definition]) => `${code} ${definition.description}`).join(' · ')}`, 'small muted'));
    reference.append(section);
  }
  const contracts = document.querySelector('#api-schemas');
  for (const [name, definition] of Object.entries(schema.components.schemas)) { const details = node('details'); details.append(node('summary', name)); const pre = node('pre', JSON.stringify(definition, null, 2), 'detail-body'); details.append(pre); contracts.append(details); }
}
reference().catch(error => { document.querySelector('#api-reference').textContent = error.message; });
