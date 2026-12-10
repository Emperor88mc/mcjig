package dev.mcjig.blindspot;

import org.bukkit.Bukkit;
import org.bukkit.Material;
import org.bukkit.World;
import org.bukkit.block.Block;
import org.bukkit.command.Command;
import org.bukkit.command.CommandSender;
import org.bukkit.plugin.java.JavaPlugin;

/**
 * A plugin with one realistic bug: it does its work on a thread it created itself.
 *
 * <p>Paper refuses world access from that thread. The block write lands anyway -- the state is set
 * before the engine's onPlace hook runs -- but AsyncCatcher throws inside the hook, the worker
 * thread dies, and every line after the write never executes. So the plugin reports
 * {@code finished=false} on a real server and {@code finished=true} against a mock, which has no
 * thread guard and no engine hooks to trip.
 *
 * <p>Nothing here is contrived: "load something off-thread, then apply it" is one of the most
 * common shapes a plugin bug takes, and the half-written result is why it is hard to see.
 */
public class BlindspotPlugin extends JavaPlugin {

    static final int X = 0;
    static final int Y = 64;
    static final int Z = 0;

    private volatile boolean finished;

    @Override
    public void onEnable() {
        getLogger().info("blindspot: enabled");
    }

    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (args.length == 1 && args[0].equalsIgnoreCase("check")) {
            sender.sendMessage("blindspot: block=" + block().getType() + " finished=" + finished);
            return true;
        }

        sender.sendMessage("blindspot: scheduling off-thread placement");
        Thread worker = new Thread(() -> {
            // BUG: world access from a thread we own.
            block().setType(Material.GOLD_BLOCK);
            // Never reached on a real server: the line above throws inside the engine.
            finished = true;
            getLogger().info("blindspot: worker finished cleanly");
        }, "blindspot-worker");
        worker.start();
        return true;
    }

    private Block block() {
        World world = Bukkit.getWorlds().get(0);
        return world.getBlockAt(X, Y, Z);
    }
}