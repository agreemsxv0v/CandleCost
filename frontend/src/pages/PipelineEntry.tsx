import { config } from '../config'
import Pipeline from './Pipeline'
import PipelineLive from './PipelineLive'

export default function PipelineEntry() {
  return config.useMock ? <Pipeline /> : <PipelineLive />
}
