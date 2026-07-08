import { AppShell, Container, Tabs, Title } from '@mantine/core'
import { AnalysisTab } from './components/AnalysisTab'
import { CaptureTab } from './components/CaptureTab'
import { SettingsTab } from './components/SettingsTab'
import { useGraphSocket } from './hooks/useGraphSocket'

export default function App() {
  const { graph, connected } = useGraphSocket()

  return (
    <AppShell header={{ height: 60 }} padding="md">
      <AppShell.Header px="md">
        <Title order={2} mt="sm">
          S19S
        </Title>
      </AppShell.Header>

      <AppShell.Main>
        <Container size="lg">
          <Tabs defaultValue="capture">
            <Tabs.List>
              <Tabs.Tab value="capture">Capture</Tabs.Tab>
              <Tabs.Tab value="analysis">Analysis</Tabs.Tab>
              <Tabs.Tab value="settings">Settings</Tabs.Tab>
            </Tabs.List>

            <Tabs.Panel value="capture" pt="md">
              <CaptureTab />
            </Tabs.Panel>

            <Tabs.Panel value="analysis" pt="md">
              <AnalysisTab graph={graph} connected={connected} />
            </Tabs.Panel>

            <Tabs.Panel value="settings" pt="md">
              <SettingsTab />
            </Tabs.Panel>
          </Tabs>
        </Container>
      </AppShell.Main>
    </AppShell>
  )
}
