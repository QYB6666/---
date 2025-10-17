import javax.swing.*;
import java.awt.*;
import java.awt.event.*;
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.Deque;
import java.util.HashSet;
import java.util.List;
import java.util.Random;
import java.util.Set;

public class Game {
	public static void main(String[] args) {
		SwingUtilities.invokeLater(() -> {
			JFrame frame = new JFrame("贪吃蛇 - 经典版");
			frame.setDefaultCloseOperation(WindowConstants.EXIT_ON_CLOSE);

			GamePanel panel = new GamePanel();
			frame.setContentPane(panel);
			frame.pack();
			frame.setLocationRelativeTo(null);

			// 菜单栏：设置（网格尺寸、格子大小、速度）
			JMenuBar menuBar = new JMenuBar();
			JMenu menuSettings = new JMenu("设置");
			JMenuItem miGrid = new JMenuItem("网格尺寸...");
			miGrid.addActionListener(e -> panel.promptChangeGridSize());
			JMenuItem miCell = new JMenuItem("格子大小...");
			miCell.addActionListener(e -> panel.promptChangeCellSize());
			JMenu menuSpeed = new JMenu("速度");
			JMenuItem spSlow = new JMenuItem("慢 (150ms)");
			spSlow.addActionListener(e -> panel.applySpeed(150));
			JMenuItem spNormal = new JMenuItem("标准 (100ms)");
			spNormal.addActionListener(e -> panel.applySpeed(100));
			JMenuItem spFast = new JMenuItem("快 (70ms)");
			spFast.addActionListener(e -> panel.applySpeed(70));
			JMenuItem spCrazy = new JMenuItem("疯狂 (40ms)");
			spCrazy.addActionListener(e -> panel.applySpeed(40));
			JMenuItem spCustom = new JMenuItem("自定义...");
			spCustom.addActionListener(e -> panel.promptChangeSpeed());
			menuSpeed.add(spSlow);
			menuSpeed.add(spNormal);
			menuSpeed.add(spFast);
			menuSpeed.add(spCrazy);
			menuSpeed.addSeparator();
			menuSpeed.add(spCustom);
			menuSettings.add(miGrid);
			menuSettings.add(miCell);
			menuSettings.add(menuSpeed);
			menuBar.add(menuSettings);

			JMenu menuGameplay = new JMenu("玩法");
			JCheckBoxMenuItem miWrap = new JCheckBoxMenuItem("边界穿越");
			miWrap.addActionListener(e -> panel.toggleWrapWalls(miWrap.isSelected()));
			JCheckBoxMenuItem miAccel = new JCheckBoxMenuItem("难度曲线(吃N次加速)", true);
			miAccel.addActionListener(e -> panel.toggleAutoAccelerate(miAccel.isSelected()));
			JCheckBoxMenuItem miSpecial = new JCheckBoxMenuItem("特殊食物", true);
			miSpecial.addActionListener(e -> panel.toggleSpecialFood(miSpecial.isSelected()));
			JMenuItem miMaxFoods = new JMenuItem("最多食物数...");
			miMaxFoods.addActionListener(e -> panel.promptChangeMaxFoods());
			JMenu menuLevel = new JMenu("关卡");
			ButtonGroup bg = new ButtonGroup();
			JRadioButtonMenuItem lv0 = new JRadioButtonMenuItem("无障碍", true);
			JRadioButtonMenuItem lv1 = new JRadioButtonMenuItem("环形边框");
			JRadioButtonMenuItem lv2 = new JRadioButtonMenuItem("十字障碍");
			bg.add(lv0); bg.add(lv1); bg.add(lv2);
			lv0.addActionListener(e -> panel.applyLevel(0));
			lv1.addActionListener(e -> panel.applyLevel(1));
			lv2.addActionListener(e -> panel.applyLevel(2));
			menuLevel.add(lv0); menuLevel.add(lv1); menuLevel.add(lv2);
			menuGameplay.add(miWrap);
			menuGameplay.add(miAccel);
			menuGameplay.add(miSpecial);
			menuGameplay.add(miMaxFoods);
			menuGameplay.add(menuLevel);
			menuBar.add(menuGameplay);

			JMenu menuTheme = new JMenu("主题");
			ButtonGroup tbg = new ButtonGroup();
			JRadioButtonMenuItem thClassic = new JRadioButtonMenuItem("经典", true);
			JRadioButtonMenuItem thNeon = new JRadioButtonMenuItem("霓虹");
			JRadioButtonMenuItem thPastel = new JRadioButtonMenuItem("马卡龙");
			tbg.add(thClassic); tbg.add(thNeon); tbg.add(thPastel);
			thClassic.addActionListener(e -> panel.applyThemeExternal("CLASSIC"));
			thNeon.addActionListener(e -> panel.applyThemeExternal("NEON"));
			thPastel.addActionListener(e -> panel.applyThemeExternal("PASTEL"));
			menuTheme.add(thClassic); menuTheme.add(thNeon); menuTheme.add(thPastel);
			menuBar.add(menuTheme);

			JMenu menuAudio = new JMenu("音效");
			JCheckBoxMenuItem miSound = new JCheckBoxMenuItem("启用音效", true);
			miSound.addActionListener(e -> panel.toggleSound(miSound.isSelected()));
			menuAudio.add(miSound);
			menuBar.add(menuAudio);
			frame.setJMenuBar(menuBar);
			frame.setVisible(true);
			panel.requestFocusInWindow();
		});
	}

	// 游戏主面板
	static class GamePanel extends JPanel implements ActionListener {
		// 网格与界面参数（可运行时调整）
		private int cellSize = 20;         // 单元格像素
		private int cols = 30;              // 列数（宽）
		private int rows = 30;              // 行数（高）
		private int widthPx = cols * cellSize;
		private int heightPx = rows * cellSize;
		private static final int INITIAL_SNAKE_LEN = 3;   // 初始长度
		private int tickMs = 100;           // 当前刷新间隔（毫秒）
		private int baseTickMs = 100;       // 难度曲线基础速度
		private final int minBaseMs = 40;   // 最低基础速度
		private final int accelerateEvery = 5; // 每吃 N 个普通食物加速
		private final int accelerateStep = 5;  // 每次加速减少毫秒

		private final javax.swing.Timer timer;
		private final Random random = new Random();

		private Deque<Point> snake = new ArrayDeque<>();
		private Set<Point> snakeSet = new HashSet<>(); // 更快的碰撞与生成检查
		// 食物系统
		private static class Food {
			Point pos;
			FoodType type;
			int ttlTicks; // <=0 表示永久
			Food(Point p, FoodType t, int ttl) { this.pos = p; this.type = t; this.ttlTicks = ttl; }
		}
		enum FoodType { NORMAL, BONUS, FAST, SLOW }
		private java.util.List<Food> foods = new java.util.ArrayList<>();
		private int maxFoods = 2;
		private boolean specialFoodEnabled = true;

		// 障碍/关卡
		private Set<Point> obstacles = new HashSet<>();
		private int levelId = 0; // 0=无, 1=边框环, 2=十字

		// 玩法开关
		private boolean wrapWalls = false;       // 边界穿越
		private boolean autoAccelerate = true;   // 难度曲线
		private int foodsEaten = 0;              // 用于计算加速
		private boolean soundEnabled = true;     // 音效开关

		// 主题配色
		enum ThemeName { CLASSIC, NEON, PASTEL }
		private ThemeName themeName = ThemeName.CLASSIC;
		private Color colorBg, colorGrid, colorSnakeBody, colorSnakeHead, colorObstacle, colorFoodNormal, colorFoodBonus, colorFoodFast, colorFoodSlow, colorHudText;

		// 临时速度效果
		private int effectTicksRemaining = 0;
		private int effectDelayDeltaMs = 0; // 负数=更快，正数=更慢
		private Direction dir = Direction.RIGHT;       // 当前方向
		private Direction nextDir = Direction.RIGHT;   // 下一帧应用的方向（防止 180° 掉头）
		private GameState state = GameState.READY;     // 游戏状态机
		private int score = 0;
		private int highScore = 0;                     // 会话内最高分

		enum Direction { UP, DOWN, LEFT, RIGHT }
		enum GameState { READY, RUNNING, PAUSED, OVER }

		GamePanel() {
			applyTheme(ThemeName.CLASSIC);
			setPreferredSize(new Dimension(widthPx, heightPx + 40)); // 预留顶部信息栏
			setBackground(new Color(30, 30, 30));
			setFocusable(true);
			initGame();

			// 计时器作为游戏循环
			timer = new javax.swing.Timer(tickMs, this);
			timer.start();

			// 键盘控制（方向、暂停、重启）
			setupKeyBindings();
		}

		private void initGame() {
			snake.clear();
			snakeSet.clear();
			score = 0;
			dir = Direction.RIGHT;
			nextDir = Direction.RIGHT;
			state = GameState.READY;
			foods.clear();
			obstacles.clear();
			foodsEaten = 0;
			baseTickMs = Math.max(minBaseMs, tickMs); // 用当前速度作为基础速度
			effectTicksRemaining = 0;
			effectDelayDeltaMs = 0;

			// 初始位置：居中水平向右
			int startRow = rows / 2;
			int startCol = cols / 2 - (INITIAL_SNAKE_LEN - 1);
			for (int i = 0; i < INITIAL_SNAKE_LEN; i++) {
				Point p = new Point(startCol + i, startRow);
				snake.addLast(p);
				snakeSet.add(p);
			}

			buildLevel(levelId);
			ensureFoods();
		}

		// 主题设置
		private void applyTheme(ThemeName name) {
			this.themeName = name;
			switch (name) {
				case CLASSIC:
					colorBg = new Color(22,22,22);
					colorGrid = new Color(40,40,40);
					colorSnakeBody = new Color(46,204,113);
					colorSnakeHead = new Color(39,174,96);
					colorObstacle = new Color(120,120,120);
					colorFoodNormal = new Color(231,76,60);
					colorFoodBonus = new Color(241,196,15);
					colorFoodFast = new Color(52,152,219);
					colorFoodSlow = new Color(155,89,182);
					colorHudText = Color.WHITE;
					break;
				case NEON:
					colorBg = new Color(8,8,12);
					colorGrid = new Color(25,25,40);
					colorSnakeBody = new Color(0,255,170);
					colorSnakeHead = new Color(0,200,140);
					colorObstacle = new Color(140,140,200);
					colorFoodNormal = new Color(255,80,120);
					colorFoodBonus = new Color(255,240,120);
					colorFoodFast = new Color(120,180,255);
					colorFoodSlow = new Color(190,120,255);
					colorHudText = new Color(230,230,255);
					break;
				case PASTEL:
					colorBg = new Color(240,245,248);
					colorGrid = new Color(220,228,235);
					colorSnakeBody = new Color(160,215,180);
					colorSnakeHead = new Color(120,190,150);
					colorObstacle = new Color(200,200,210);
					colorFoodNormal = new Color(255,150,150);
					colorFoodBonus = new Color(255,215,120);
					colorFoodFast = new Color(150,200,255);
					colorFoodSlow = new Color(200,160,230);
					colorHudText = new Color(30,30,30);
					break;
			}
			repaint();
		}

		private void buildLevel(int id) {
			obstacles.clear();
			if (id == 1) {
				// 环形边框，距边 2 格
				int m = 2;
				for (int x = m; x < cols - m; x++) {
					obstacles.add(new Point(x, m));
					obstacles.add(new Point(x, rows - 1 - m));
				}
				for (int y = m; y < rows - m; y++) {
					obstacles.add(new Point(m, y));
					obstacles.add(new Point(cols - 1 - m, y));
				}
			} else if (id == 2) {
				// 十字
				int cx = cols / 2; int cy = rows / 2;
				for (int x = 2; x < cols - 2; x++) obstacles.add(new Point(x, cy));
				for (int y = 2; y < rows - 2; y++) obstacles.add(new Point(cx, y));
			}
			// 确保不与蛇重叠
			obstacles.removeAll(snakeSet);
		}

		private void setupKeyBindings() {
			// 使用键绑定在 Swing EDT 上更稳定
			InputMap im = getInputMap(JComponent.WHEN_IN_FOCUSED_WINDOW);
			ActionMap am = getActionMap();

			im.put(KeyStroke.getKeyStroke(KeyEvent.VK_UP, 0), "UP");
			im.put(KeyStroke.getKeyStroke(KeyEvent.VK_W, 0), "UP");
			im.put(KeyStroke.getKeyStroke(KeyEvent.VK_DOWN, 0), "DOWN");
			im.put(KeyStroke.getKeyStroke(KeyEvent.VK_S, 0), "DOWN");
			im.put(KeyStroke.getKeyStroke(KeyEvent.VK_LEFT, 0), "LEFT");
			im.put(KeyStroke.getKeyStroke(KeyEvent.VK_A, 0), "LEFT");
			im.put(KeyStroke.getKeyStroke(KeyEvent.VK_RIGHT, 0), "RIGHT");
			im.put(KeyStroke.getKeyStroke(KeyEvent.VK_D, 0), "RIGHT");
			im.put(KeyStroke.getKeyStroke(KeyEvent.VK_P, 0), "PAUSE");
			im.put(KeyStroke.getKeyStroke(KeyEvent.VK_SPACE, 0), "RESTART");
			im.put(KeyStroke.getKeyStroke(KeyEvent.VK_ENTER, 0), "RESTART");

			am.put("UP", new AbstractAction() {
				@Override public void actionPerformed(ActionEvent e) { turn(Direction.UP); }
			});
			am.put("DOWN", new AbstractAction() {
				@Override public void actionPerformed(ActionEvent e) { turn(Direction.DOWN); }
			});
			am.put("LEFT", new AbstractAction() {
				@Override public void actionPerformed(ActionEvent e) { turn(Direction.LEFT); }
			});
			am.put("RIGHT", new AbstractAction() {
				@Override public void actionPerformed(ActionEvent e) { turn(Direction.RIGHT); }
			});
			am.put("PAUSE", new AbstractAction() {
				@Override public void actionPerformed(ActionEvent e) { togglePause(); }
			});
			am.put("RESTART", new AbstractAction() {
				@Override public void actionPerformed(ActionEvent e) {
					if (state == GameState.READY) {
						startGame();
					} else if (state == GameState.OVER) {
						restart();
					}
				}
			});
		}


		private void togglePause() {
			if (state == GameState.RUNNING) {
				state = GameState.PAUSED;
			} else if (state == GameState.PAUSED) {
				state = GameState.RUNNING;
			}
			repaint();
		}

		private void startGame() {
			if (state == GameState.READY) {
				state = GameState.RUNNING;
				repaint();
			}
		}

		private void restart() {
			initGame();
			state = GameState.RUNNING;
			repaint();
		}

		private void turn(Direction d) {
			// 防止 180° 反向：基于当前 dir 判断
			switch (d) {
				case UP:
					if (dir != Direction.DOWN) nextDir = Direction.UP;
					break;
				case DOWN:
					if (dir != Direction.UP) nextDir = Direction.DOWN;
					break;
				case LEFT:
					if (dir != Direction.RIGHT) nextDir = Direction.LEFT;
					break;
				case RIGHT:
					if (dir != Direction.LEFT) nextDir = Direction.RIGHT;
					break;
			}
		}

		@Override
		public void actionPerformed(ActionEvent e) {
			if (state != GameState.RUNNING) {
				repaint();
				return;
			}

			// 食物 TTL 倒计时与回收
			boolean removed = false;
			for (java.util.Iterator<Food> it = foods.iterator(); it.hasNext();) {
				Food f = it.next();
				if (f.ttlTicks > 0) {
					f.ttlTicks--;
					if (f.ttlTicks == 0) { it.remove(); removed = true; }
				}
			}
			if (removed) ensureFoods();

			// 处理临时速度效果倒计时
			if (effectTicksRemaining > 0) {
				effectTicksRemaining--;
				if (effectTicksRemaining == 0) {
					effectDelayDeltaMs = 0;
					updateTimerDelay();
				}
			}

			dir = nextDir; // 应用下一步方向
			step();
			repaint();
		}

		private void step() {
			Point head = snake.peekLast();
			Point next = new Point(head);

			switch (dir) {
				case UP:    next.translate(0, -1); break;
				case DOWN:  next.translate(0, 1);  break;
				case LEFT:  next.translate(-1, 0); break;
				case RIGHT: next.translate(1, 0);  break;
			}

			// 边界处理：包裹或死亡
			if (wrapWalls) {
				if (next.x < 0) next.x = cols - 1;
				if (next.x >= cols) next.x = 0;
				if (next.y < 0) next.y = rows - 1;
				if (next.y >= rows) next.y = 0;
			} else {
				if (next.x < 0 || next.x >= cols || next.y < 0 || next.y >= rows) {
					gameOver();
					return;
				}
			}

			// 撞到自身（注意尾巴移动前后问题：如果没吃到食物，尾巴会移走，
			// 但如果 next 等于当前尾巴，且本回合不吃食物，则可行；
			// 这里用一个小技巧：先判断吃不吃到食物，再决定是否允许 next == tail）
			Point tail = snake.peekFirst();
			Food foodToEat = findFoodAt(next);
			boolean willEat = (foodToEat != null);
			boolean hitsBody = snakeSet.contains(next) && !(next.equals(tail) && !willEat);
			if (hitsBody) {
				gameOver();
				return;
			}
			// 撞到障碍
			if (obstacles.contains(next)) {
				gameOver();
				return;
			}

			// 前进：加头
			snake.addLast(next);
			snakeSet.add(next);

			if (willEat) {
				applyFoodEffect(foodToEat);
				foods.remove(foodToEat);
				ensureFoods();
			} else {
				// 不吃就移除尾
				Point removed = snake.removeFirst();
				snakeSet.remove(removed);
			}
		}

		private Food findFoodAt(Point p) {
			for (Food f : foods) {
				if (f.pos.equals(p)) return f;
			}
			return null;
		}

		private void applyFoodEffect(Food f) {
			switch (f.type) {
				case NORMAL:
					score += 10; foodsEaten++;
					break;
				case BONUS:
					score += 30; foodsEaten++;
					break;
				case FAST:
					score += 10; foodsEaten++;
					effectDelayDeltaMs = -20; effectTicksRemaining = 60; updateTimerDelay();
					break;
				case SLOW:
					score += 10; foodsEaten++;
					effectDelayDeltaMs = +30; effectTicksRemaining = 60; updateTimerDelay();
					break;
			}
			highScore = Math.max(highScore, score);
			// 吃到食物时不移除尾巴 -> 已通过 willEat 分支保留增长
			if (autoAccelerate && foodsEaten > 0 && foodsEaten % accelerateEvery == 0) {
				baseTickMs = Math.max(minBaseMs, baseTickMs - accelerateStep);
				updateTimerDelay();
			}
			// 音效占位
			if (soundEnabled) java.awt.Toolkit.getDefaultToolkit().beep();
		}

		private void updateTimerDelay() {
			int target = Math.max(10, baseTickMs + effectDelayDeltaMs);
			this.tickMs = target;
			timer.setDelay(this.tickMs);
		}

		private void gameOver() {
			state = GameState.OVER;
			if (soundEnabled) {
				java.awt.Toolkit.getDefaultToolkit().beep();
			}
		}

		private void ensureFoods() {
			while (foods.size() < maxFoods) {
				Food nf = randomFood();
				if (nf == null) return; // 满图
				foods.add(nf);
			}
		}

		private Food randomFood() {
			if (snake.size() + obstacles.size() + foods.size() >= cols * rows) return null;
			int tries = 0;
			while (tries++ < 1000) {
				int x = random.nextInt(cols);
				int y = random.nextInt(rows);
				Point p = new Point(x, y);
				if (snakeSet.contains(p) || obstacles.contains(p) || findFoodAt(p) != null) continue;
				FoodType t = FoodType.NORMAL;
				int ttl = 0;
				if (specialFoodEnabled && random.nextInt(100) < 20) { // 20% 特殊
					int r = random.nextInt(3);
					if (r == 0) t = FoodType.BONUS; else if (r == 1) t = FoodType.FAST; else t = FoodType.SLOW;
					ttl = 200; // 特殊食物带时效
				}
				return new Food(p, t, ttl);
			}
			return null;
		}

		@Override
		protected void paintComponent(Graphics g) {
			super.paintComponent(g);

			Graphics2D g2 = (Graphics2D) g.create();
			// 打开抗锯齿以获得更好的文本效果
			g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);

			// 绘制游玩区域背景
			int boardTop = 40; // 顶部状态栏高度
			g2.setColor(colorBg);
			g2.fillRect(0, boardTop, widthPx, heightPx);

			// 画网格（浅色线）
			g2.setColor(colorGrid);
			for (int x = 0; x <= cols; x++) {
				g2.drawLine(x * cellSize, boardTop, x * cellSize, boardTop + heightPx);
			}
			for (int y = 0; y <= rows; y++) {
				g2.drawLine(0, boardTop + y * cellSize, widthPx, boardTop + y * cellSize);
			}

			// 画障碍
			if (!obstacles.isEmpty()) {
				g2.setColor(colorObstacle);
				for (Point p : obstacles) {
					fillCell(g2, p.x, p.y, boardTop, 2);
				}
			}

			// 画食物
			for (Food f : foods) {
				Color c;
				switch (f.type) {
					case NORMAL: c = colorFoodNormal; break;
					case BONUS:  c = colorFoodBonus; break;
					case FAST:   c = colorFoodFast; break;
					case SLOW:   c = colorFoodSlow; break;
					default:     c = colorFoodNormal;
				}
				g2.setColor(c);
				fillCell(g2, f.pos.x, f.pos.y, boardTop, 6);
			}

			// 画蛇
			if (!snake.isEmpty()) {
				// 身体
				g2.setColor(colorSnakeBody);
				for (Point p : snake) {
					fillCell(g2, p.x, p.y, boardTop, 4);
				}
				// 头部更亮一点
				Point head = snake.peekLast();
				g2.setColor(colorSnakeHead);
				fillCell(g2, head.x, head.y, boardTop, 3);
			}

			// 顶部信息栏
			g2.setColor(colorHudText);
			g2.setFont(g2.getFont().deriveFont(Font.BOLD, 16f));
			String status;
			switch (state) {
				case READY: status = "待开始 (Enter/Space 开始)"; break;
				case RUNNING: status = "进行中 (P 暂停)"; break;
				case PAUSED: status = "已暂停 (P 继续)"; break;
				case OVER: status = "已结束 (Enter/Space 重开)"; break;
				default: status = "";
			}
			String extra = String.format("  速度:%dms%s%s", tickMs,
					autoAccelerate ? "↑" : "",
					wrapWalls ? "  边界穿越" : "");
			g2.drawString("分数: " + score + "   最高: " + highScore + "   状态: " + status + extra, 10, 24);

			// 覆盖提示：开始、暂停、结束
			if (state == GameState.READY) {
				drawOverlay(g2, "开始游戏");
			} else if (state == GameState.PAUSED) {
				drawOverlay(g2, "暂停");
			} else if (state == GameState.OVER) {
				drawOverlay(g2, "游戏结束");
			}

			g2.dispose();
		}

		private void drawOverlay(Graphics2D g2, String title) {
			Composite old = g2.getComposite();
			g2.setComposite(AlphaComposite.getInstance(AlphaComposite.SRC_OVER, 0.7f));
			g2.setColor(Color.BLACK);
			g2.fillRect(0, 40, widthPx, heightPx);
			g2.setComposite(old);

			g2.setColor(colorHudText);
			g2.setFont(g2.getFont().deriveFont(Font.BOLD, 36f));
			String t = title;
			int tw = g2.getFontMetrics().stringWidth(t);
			g2.drawString(t, (widthPx - tw) / 2, 120);

			g2.setFont(g2.getFont().deriveFont(Font.PLAIN, 18f));
			List<String> lines;
			switch (state) {
				case READY:
					lines = Arrays.asList(
							"按 Enter 或 Space 开始",
							"方向键/WASD 控制方向，禁止 180° 反向",
							"P 暂停/继续"
					);
					break;
				case PAUSED:
					lines = Arrays.asList(
							"按 P 继续",
							"方向键/WASD 控制方向",
							"撞墙或自撞会结束游戏"
					);
					break;
				case OVER:
					lines = Arrays.asList(
							"按 Enter 或 Space 重开",
							"最终分数: " + score,
							"最高分: " + highScore
					);
					break;
				default:
					lines = Arrays.asList(
							"方向键/WASD 控制方向，禁止 180° 反向",
							"P 暂停/继续",
							"祝你玩得开心"
					);
			}
			int y = 160;
			for (String line : lines) {
				int w = g2.getFontMetrics().stringWidth(line);
				g2.drawString(line, (widthPx - w) / 2, y);
				y += 28;
			}
		}

		private void fillCell(Graphics2D g2, int gridX, int gridY, int boardTop, int padding) {
			int x = gridX * cellSize + padding;
			int y = boardTop + gridY * cellSize + padding;
			int size = cellSize - padding * 2;
			g2.fillRoundRect(x, y, size, size, 6, 6);
		}

		// 菜单：网格尺寸调整
		void promptChangeGridSize() {
			JTextField tfCols = new JTextField(String.valueOf(cols));
			JTextField tfRows = new JTextField(String.valueOf(rows));
			JPanel panel = new JPanel(new GridLayout(0, 2, 8, 8));
			panel.add(new JLabel("列 (宽):")); panel.add(tfCols);
			panel.add(new JLabel("行 (高):")); panel.add(tfRows);
			int res = JOptionPane.showConfirmDialog(this, panel, "设置网格尺寸", JOptionPane.OK_CANCEL_OPTION, JOptionPane.PLAIN_MESSAGE);
			if (res == JOptionPane.OK_OPTION) {
				try {
					int newCols = Integer.parseInt(tfCols.getText().trim());
					int newRows = Integer.parseInt(tfRows.getText().trim());
					if (newCols < 8 || newCols > 100 || newRows < 8 || newRows > 100) {
						JOptionPane.showMessageDialog(this, "范围：8 - 100", "无效输入", JOptionPane.WARNING_MESSAGE);
						return;
					}
					applyBoardConfig(newCols, newRows, this.cellSize);
				} catch (NumberFormatException ex) {
					JOptionPane.showMessageDialog(this, "请输入有效整数", "无效输入", JOptionPane.WARNING_MESSAGE);
				}
			}
			requestFocusInWindow();
		}

		// 菜单：格子大小调整
		void promptChangeCellSize() {
			String v = JOptionPane.showInputDialog(this, "格子大小 (像素, 10-60)", String.valueOf(cellSize));
			if (v == null) { requestFocusInWindow(); return; }
			try {
				int newCell = Integer.parseInt(v.trim());
				if (newCell < 10 || newCell > 60) {
					JOptionPane.showMessageDialog(this, "范围：10 - 60", "无效输入", JOptionPane.WARNING_MESSAGE);
					requestFocusInWindow();
					return;
				}
				applyBoardConfig(this.cols, this.rows, newCell);
			} catch (NumberFormatException ex) {
				JOptionPane.showMessageDialog(this, "请输入有效整数", "无效输入", JOptionPane.WARNING_MESSAGE);
			}
			requestFocusInWindow();
		}

		// 菜单：速度预设与自定义
		void applySpeed(int delayMs) {
			this.tickMs = Math.max(20, Math.min(1000, delayMs));
			timer.setDelay(this.tickMs);
			requestFocusInWindow();
		}

		void promptChangeSpeed() {
			String v = JOptionPane.showInputDialog(this, "刷新间隔毫秒 (20-1000, 数值越小越快)", String.valueOf(tickMs));
			if (v == null) { requestFocusInWindow(); return; }
			try {
				int ms = Integer.parseInt(v.trim());
				applySpeed(ms);
			} catch (NumberFormatException ex) {
				JOptionPane.showMessageDialog(this, "请输入有效整数", "无效输入", JOptionPane.WARNING_MESSAGE);
			}
			requestFocusInWindow();
		}

		private void applyBoardConfig(int newCols, int newRows, int newCellSize) {
			this.cols = newCols;
			this.rows = newRows;
			this.cellSize = newCellSize;
			this.widthPx = cols * cellSize;
			this.heightPx = rows * cellSize;
			setPreferredSize(new Dimension(widthPx, heightPx + 40));
			revalidate();
			Window w = SwingUtilities.getWindowAncestor(this);
			if (w instanceof JFrame) {
				((JFrame) w).pack();
			}
			initGame(); // 回到 READY 状态
			repaint();
			requestFocusInWindow();
		}

		// 菜单操作实现
		void toggleWrapWalls(boolean on) { this.wrapWalls = on; requestFocusInWindow(); }
		void toggleAutoAccelerate(boolean on) { this.autoAccelerate = on; requestFocusInWindow(); }
		void toggleSpecialFood(boolean on) { this.specialFoodEnabled = on; ensureFoods(); requestFocusInWindow(); }
		void toggleSound(boolean on) { this.soundEnabled = on; requestFocusInWindow(); }

		void promptChangeMaxFoods() {
			String v = JOptionPane.showInputDialog(this, "最多同时存在的食物数量 (1-5)", String.valueOf(maxFoods));
			if (v == null) { requestFocusInWindow(); return; }
			try {
				int n = Integer.parseInt(v.trim());
				if (n < 1 || n > 5) {
					JOptionPane.showMessageDialog(this, "范围：1 - 5", "无效输入", JOptionPane.WARNING_MESSAGE);
					requestFocusInWindow();
					return;
				}
				this.maxFoods = n;
				ensureFoods();
			} catch (NumberFormatException ex) {
				JOptionPane.showMessageDialog(this, "请输入有效整数", "无效输入", JOptionPane.WARNING_MESSAGE);
			}
			requestFocusInWindow();
		}

		void applyLevel(int id) { this.levelId = id; initGame(); repaint(); requestFocusInWindow(); }

		void applyThemeExternal(String name) {
			try {
				ThemeName t = ThemeName.valueOf(name);
				applyTheme(t);
			} catch (Exception ignore) {}
			requestFocusInWindow();
		}
	}
}
