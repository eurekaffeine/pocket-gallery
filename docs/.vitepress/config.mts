import { defineConfig } from 'vitepress'
import { fileURLToPath } from 'node:url'
import { dirname, resolve } from 'node:path'

const configDir = dirname(fileURLToPath(import.meta.url))

export default defineConfig({
  lang: 'zh-Hans',
  title: '破壳萌图鉴',
  description: '把完整图鉴装进口袋。查图鉴、看资料、算对战、配队伍。',
  outDir: resolve(configDir, '../.vuepress/dist'),
  vite: {
    publicDir: resolve(configDir, '../.vuepress/public'),
    plugins: [{
      name: 'localize-vitepress-nav-landmarks',
      enforce: 'pre',
      transform(source, id) {
        if (!/\/vitepress\/dist\/client\/theme-default\/components\/VPNavBar(?:Menu|Hamburger|Extra)\.vue$/.test(id)) return
        return source.replace('Main Navigation', '主导航')
          .replace('aria-label="mobile navigation"', 'aria-label="导航菜单"')
          .replace('label="extra navigation"', 'label="更多导航选项"')
      },
    }],
  },
  cleanUrls: true,
  lastUpdated: true,
  sitemap: { hostname: 'https://www.pocket-gallery.cn/' },
  head: [
    ['link', { rel: 'icon', href: '/favicon.ico' }],
    ['meta', { name: 'theme-color', content: '#d60032' }],
    ['meta', { property: 'og:type', content: 'website' }],
    ['meta', { property: 'og:image', content: 'https://www.pocket-gallery.cn/hero.png' }],
  ],
  themeConfig: {
    logo: '/logo.png',
    siteTitle: '破壳萌图鉴',
    search: {
      provider: 'local',
      options: { translations: {
        button: { buttonText: '搜索', buttonAriaLabel: '搜索本站' },
        modal: {
          displayDetails: '显示详细内容', resetButtonTitle: '清空搜索', backButtonTitle: '关闭搜索', noResultsText: '未找到相关结果：',
          footer: {
            selectText: '选择', selectKeyAriaLabel: '回车键', navigateText: '切换',
            navigateUpKeyAriaLabel: '上方向键', navigateDownKeyAriaLabel: '下方向键', closeText: '关闭', closeKeyAriaLabel: '退出键',
          },
        },
      } },
    },
    nav: [
      { text: '功能亮点', link: '/#features' },
      { text: '更新日志', link: '/release-notes/' },
      { text: '常见问题', link: '/faq/' },
      { text: '支持我们', link: '/support-us/' },
      { text: '下载', link: '/#download' },
      { text: '国际版', link: 'https://eurekaffeine.github.io/pocket-gallery/' },
    ],
    outline: { label: '本页目录', level: [2, 3] },
    darkModeSwitchLabel: '外观',
    darkModeSwitchTitle: '切换到深色模式',
    lightModeSwitchTitle: '切换到浅色模式',
    skipToContentLabel: '跳转到正文',
    sidebarMenuLabel: '菜单',
    returnToTopLabel: '返回顶部',
    lastUpdated: { text: '最后更新' },
    notFound: { title: '未找到页面', quote: '该页面不存在或已移动。', linkLabel: '返回首页', linkText: '返回首页' },
    docFooter: { prev: false, next: false },
  },
})
