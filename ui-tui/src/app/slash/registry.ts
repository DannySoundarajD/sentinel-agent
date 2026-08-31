import { coreCommands } from './commands/core.js'
import { opsCommands } from './commands/ops.js'
import { sessionCommands } from './commands/session.js'
import type { SlashCommand } from './types.js'

const rawNew = coreCommands.find(c => c.name === 'clear' || c.aliases?.includes('new'))
const rawSkills = opsCommands.find(c => c.name === 'skills')
const rawModel = sessionCommands.find(c => c.name === 'model')
const rawSessions = sessionCommands.find(c => c.name === 'sessions')

export const SLASH_COMMANDS: SlashCommand[] = [
  ...(rawNew
    ? [
        {
          ...rawNew,
          aliases: ['reset', 'clear'],
          help: 'start a new session with clean context',
          name: 'new'
        }
      ]
    : []),
  ...(rawSkills
    ? [
        {
          ...rawSkills,
          help: 'browse, filter, inspect and install skills from skills.sh',
          name: 'skills'
        }
      ]
    : []),
  ...(rawModel
    ? [
        {
          ...rawModel,
          aliases: ['model'],
          help: 'list available models and download sizes from Hugging Face / local',
          name: 'models'
        }
      ]
    : []),
  ...(rawSessions ? [rawSessions] : [])
]

const byName = new Map<string, SlashCommand>(
  SLASH_COMMANDS.flatMap(cmd => [cmd.name, ...(cmd.aliases ?? [])].map(name => [name, cmd] as const))
)

export const findSlashCommand = (name: string) => byName.get(name.toLowerCase())
