import { createApp } from 'vue'
import './styles/tokens.css'
import './styles/components.css'
import './styles/theme.css'
import './styles/typography.css'
import './styles/reference-layout.css'
import './styles/viewport.css'
import router from './router'
import App from './App.vue'

const app = createApp(App)
app.use(router)
app.mount('#app')
