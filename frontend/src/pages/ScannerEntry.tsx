import { config } from '../config'
import Scanner from './Scanner'
import ScannerLive from './ScannerLive'

export default function ScannerEntry() {
  return config.useMock ? <Scanner /> : <ScannerLive />
}
