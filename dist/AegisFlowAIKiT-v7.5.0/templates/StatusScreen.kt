package __PACKAGE__.ui.blocks

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import __PACKAGE__.ui.theme.AppTheme

enum class DeviceState(val label: String) {
    LOADING("正在加载"), EMPTY("暂无数据"), ERROR("读取失败"), DENIED("无访问权限"),
    OFFLINE("离线"), WARNING("需关注"), ONLINE("在线")
}

@Composable
fun StatusScreen(device: String, state: DeviceState, reading: String?, onRetry: () -> Unit) {
    Scaffold { insets ->
        Column(
            modifier = Modifier.padding(insets).fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            Text(device, style = MaterialTheme.typography.titleLarge)
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    val colors = MaterialTheme.colorScheme
                    val tint = when (state) {
                        DeviceState.ERROR -> colors.error
                        DeviceState.WARNING -> colors.tertiary
                        DeviceState.ONLINE -> colors.primary
                        else -> colors.onSurfaceVariant
                    }
                    Text(state.label, style = MaterialTheme.typography.titleMedium, color = tint)
                    if (state == DeviceState.ONLINE) Text(reading ?: "暂无读数")
                    if (state == DeviceState.OFFLINE || state == DeviceState.ERROR) {
                        FilledTonalButton(onClick = onRetry) { Text("重新连接") }
                    }
                }
            }
        }
    }
}

@Preview
@Composable
private fun StatusLightPreview() {
    AppTheme(darkTheme = false) { StatusScreen("采集站", DeviceState.ONLINE, "24 °C") {} }
}

@Preview
@Composable
private fun StatusDarkPreview() {
    AppTheme(darkTheme = true) { StatusScreen("采集站", DeviceState.OFFLINE, null) {} }
}
