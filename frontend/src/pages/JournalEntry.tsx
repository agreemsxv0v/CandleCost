import { config } from '../config'
import Journal from './Journal'
import JournalLive from './JournalLive'

export default function JournalEntry() {
  return config.useMock ? <Journal /> : <JournalLive />
}
